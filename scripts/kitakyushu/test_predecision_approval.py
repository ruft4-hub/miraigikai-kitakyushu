"""CLI approval lifecycle tests; all ledger and database state is synthetic."""
import contextlib
from datetime import datetime, timezone
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_predecision_import import files, fixture_plan, fake_after
import execute_predecision_import as executor
import predecision_import_common as common
import verify_predecision_import as verifier


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        for module in (common, executor):
            stack.enter_context(patch.object(module, "STATE", self.root))
        (self.root / "operator.lock").touch(mode=0o600)
        self.image = "fixture-image"
        for module in (executor, verifier):
            stack.enter_context(patch.object(module, "identify", return_value=([], [], self.image)))
        self.sql = stack.enter_context(patch.object(executor, "sql"))
        self.clock = stack.enter_context(patch.object(executor, "datetime"))
        self.clock.now.return_value = datetime(2030, 1, 1, tzinfo=timezone.utc)
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        data = files()
        self.plan, basics = fixture_plan(data)
        self.inputs = []
        for key, (obj, digest) in data.items():
            path = self.root / key
            self.assertEqual(common.save(path, obj), digest)
            flag = "--" + key.replace("_", "-")
            self.inputs.extend([flag, str(path), flag + "-sha256", digest])
        self.plan["baseline"]["schema"] = dict(
            triggers=[dict(name="record_bill_status_change", relation="bills",
                           definition="AFTER INSERT", tgenabled="O")],
            columns=[], indexes=[dict(indexdef="CREATE UNIQUE INDEX fixture (slug)", tablename="bills")])
        self.plan.update(schema_version=1, restore_defaults=[], inputs={k: v[1] for k, v in data.items()},
                         session=dict(id=basics["session_id"], slug=basics["session_slug"]),
                         code_sha256=common.plan_code_hash())
        self.read = stack.enter_context(patch.object(verifier, "read", return_value=fake_after(self.plan)))
        self.first = self.bundle("first", self.plan)
        alternate = dict(self.plan, target={"system_identifier": "456"})
        self.other = self.bundle("other", alternate)
        self.current = self.root / "approval.sha256"
        self.current.write_text(self.first["approval"][1])
        self.current.chmod(0o600)

    def bundle(self, name, plan):
        folder = self.root / name
        folder.mkdir(mode=0o700)
        records = {}

        def put(key, obj, path=None):
            path = path or folder / key
            digest = common.save(path, obj)
            records[key] = (path, digest)
            return digest

        digest = put("plan", plan)
        backup = folder / "archive"
        backup.write_bytes(b"synthetic archive")
        backup.chmod(0o600)
        b = dict(status="backed_up", target=plan["target"], plan_sha256=digest,
                 code_sha256=plan["code_sha256"], backup_sha256=common.sha(backup.read_bytes()))
        bh = put("backup-record", b)
        rh = put("restore-record", dict(b, status="restore_verified", isolated_image=self.image,
                                        backup_record_sha256=bh))
        binding = executor.binding(plan, digest, b, bh, rh)
        ah = put("approval", dict(binding, approved_at="2029-01-01T00:00:00Z",
                                  expires_at="2031-01-01T00:00:00Z", schema_version=1,
                                  scope="local_draft_insert_only", operator_approved=True,
                                  production_authorized=False, automatic_publish=False))
        history = self.root / ("approved-" + ah + ".sha256")
        history.write_text(ah)
        history.chmod(0o600)
        gov = dict(binding, approval_sha256=ah)
        hh = put("rehearsal", dict(gov, status="rehearsal_rolled_back"))
        attempt = dict(gov, rehearsal_sha256=hh, status="commit_outcome_unknown_until_verified")
        put("attempt", attempt, self.root / (digest + ".apply-attempt.json"))
        return records

    def invoke(self, mode, swap=None):
        verify = mode == "verify"
        argv = ["fixture"] + ([] if verify else [mode]) + self.inputs.copy()
        for key, pair in self.first.items():
            if key == "attempt" and not verify:
                continue
            path, digest = self.other[key] if key == swap else pair
            argv.extend(["--" + key, str(path)])
            if not verify or key in ("plan", "attempt"):
                argv.extend(["--" + key + "-sha256", digest])
        if not verify:
            argv.extend(["--backup", str(self.root / "first/archive")])
        argv.extend(["--output", str(self.root / "result")])
        with patch.object(sys, "argv", argv):
            (verifier if verify else executor).main()

    def test_expired_approval_with_current_basics(self):
        self.clock.now.return_value = datetime(2032, 1, 1, tzinfo=timezone.utc)
        for mode in ("apply", "rehearse"):
            with self.assertRaisesRegex(ValueError, "approval expired"):
                self.invoke(mode)
        self.sql.assert_not_called()

    def test_withdrawn_or_replaced_current_approval(self):
        for replacement in (None, self.other["approval"][1]):
            if replacement is None:
                self.current.unlink()
            else:
                self.current.write_text(replacement)
                self.current.chmod(0o600)
            for mode in ("apply", "rehearse"):
                with self.assertRaisesRegex(ValueError, "trust"):
                    self.invoke(mode)
        self.sql.assert_not_called()

    def test_authorized_apply_then_verify_after_expiration(self):
        import plan_predecision_import as planner
        self.first["attempt"][0].unlink()
        self.invoke("apply")
        self.sql.assert_called_once()
        receipt = self.root / "result"
        self.assertEqual(common.load(receipt)[0]["status"], "commit_acknowledged_pending_verification")
        receipt.unlink()
        self.current.unlink()
        with patch.object(planner, "datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime(2100, 1, 1, tzinfo=timezone.utc)
            self.invoke("verify")
        result = common.load(receipt)[0]
        self.assertEqual(result["status"], "verified")
        self.assertTrue(result["execution_evidence_verified"] and result["database_match"])

    def test_foreign_evidence_is_rejected(self):
        for key in ("approval", "backup-record", "restore-record", "rehearsal", "attempt"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "SHA-256|attempt record mismatch"):
                self.invoke("verify", swap=key)
            self.assertFalse((self.root / "result").exists())
        self.read.assert_not_called()
