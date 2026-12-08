# 議決前の新規議案をローカルへ一括登録する

対象は既存の実会期に新規作成する市長提出議案の draft。議案ごとに通常版と詳細版を登録する。
議決情報はNULL、結果メタデータは0行、初期状態履歴は既存トリガーが記録する。
既存議案と会期を更新する命令は登録SQLに含めない。
この文書の実行例は後続工程向け。承認済みの本文と、運営者によるローカル登録承認を両方用意する。

## 基本情報

日時と提出者は根拠を確認して記入する。以下は架空の1議案分。
実行時は全対象について1行ずつ用意する。件数にはサンプル行を含める。
`evidence_ref` は確認記録を指す管理用識別子であり、DBへ送らない。
`valid_until` は状態確認の有効期限として運営者が設定する。期限を過ぎたら再確認して計画を生成する。

```json
{
  "schema_version": 1,
  "session_slug": "2031-01-fixture",
  "session_id": "10000000-0000-4000-8000-000000000001",
  "checked_at": "2031-01-10T12:00:00+09:00",
  "valid_until": "2031-01-11T12:00:00+09:00",
  "expected_before": {
    "diet_sessions": 1,
    "bills": 0,
    "bill_contents": 0,
    "local_bill_metadata": 0,
    "bill_status_changes": 0
  },
  "records": [
    {
      "number": 143,
      "slug": "2031-01-143",
      "bill_number": "議案第143号",
      "proposer": "架空市長",
      "submitted_date": "2031-01-10",
      "status": "introduced",
      "evidence_ref": "確認記録-001"
    }
  ]
}
```

許容する状態は `introduced` と `deliberating`。不明・議決済み・欠落が1件でもあれば停止。
出典方針には会期リンクと対象番号を記録する。第144号の直接PDFは使わず、
他の議案も既存の公開用候補の資料URLと本文をそのまま保持する。
公開用本文に管理情報を移さない。2種類の禁止PDFを検査し、承認済み予算PDFを保持する。

## 接続先の指定

別途確認済みのローカル環境の情報を `target.json` に記入する。
キーは `context`（Docker context名）、`socket`（Unixソケットの絶対パス）、
`project`（`supabase_db_<project>` の接尾部）、`container_id`（省略なしのID）、
`system_identifier`（`pg_control_system().system_identifier` の十進文字列）。
DB名は `postgres`。コンテナIDは固定し、SQLはコンテナのUnixソケットに送る。
接続文字列、認証情報、別環境への切替引数を用意しない。
実行環境で `DOCKER_HOST`、`DOCKER_CONTEXT`、`DOCKER_CONFIG` が有効なら停止する。

## 計画・バックアップ・登録

`RUN` は正規化済みの絶対パスで、Git管理外の所有者専用ディレクトリ（0700）。
`SRC` に指定の4ファイル、`RUN` に確認済みの基本情報と接続先のピンを置く。
出力は0600で新規作成し、同名の既存ファイルがあれば停止する。
以下の `*_SHA` は信頼できる元の記録の値をセットする。ファイルが変わったときに
現物のハッシュで期待値を上書きして続行しない。

```bash
common=(
  --candidate "$SRC/public-projection-candidate-34.json" --candidate-sha256 "$CANDIDATE_SHA"
  --verification "$SRC/public-projection-verification-34.json" --verification-sha256 "$VERIFICATION_SHA"
  --content-approval "$SRC/final-content-approval-v3.json" --content-approval-sha256 "$CONTENT_SHA"
  --source-policy "$SRC/shared-pdf-source-policy-approval.json" --source-policy-sha256 "$POLICY_SHA"
  --basics "$RUN/basics.json" --basics-sha256 "$BASICS_SHA"
)

python3 -B scripts/kitakyushu/plan_predecision_import.py "${common[@]}" \
  --target "$RUN/target.json" --target-sha256 "$TARGET_SHA" --output "$RUN/plan.json"

# 上の出力を PLAN_SHA に記録する。
planned=(--plan "$RUN/plan.json" --plan-sha256 "$PLAN_SHA")
backed=(--backup "$RUN/database.dump")
python3 -B scripts/kitakyushu/execute_predecision_import.py backup \
  "${common[@]}" "${planned[@]}" "${backed[@]}" --output "$RUN/backup.json"

# BACKUP_RECORD_SHA は backup コマンドの出力。
backup_ref=(--backup-record "$RUN/backup.json" --backup-record-sha256 "$BACKUP_RECORD_SHA")
python3 -B scripts/kitakyushu/execute_predecision_import.py restore-check \
  "${common[@]}" "${planned[@]}" "${backed[@]}" "${backup_ref[@]}" \
  --output "$RUN/restore.json"
```

復元確認はローカルで利用可能な同一イメージの別コンテナへ、ネットワークなし・マウントなしで行う。
所有者・GRANTを除いて復元し、対象5表の既存行・制約・インデックス・トリガーを照合する。
ロールや拡張機能の依存で復元に失敗するイメージでは完了記録を出さない。
この確認は本番と同じ権限やDB全体の災害復旧手順まで保証しない。

運営者が実物の計画、基本情報、バックアップ、復元記録を確認して `approval.json` を作る。
厳密なキーは `schema_version: 1`、`scope: "local_draft_insert_only"`、
`operator_approved: true`、`production_authorized: false`、`automatic_publish: false`、
さらに `plan_sha256`、`basics_sha256`、`target`、`backup_sha256`、
`backup_record_sha256`、`restore_record_sha256`、`code_sha256`。
`target` と `code_sha256` は計画の値を使う。`backup_sha256` はダンプ自体の値。
承認記録のハッシュを運営者から受領する。プログラムに承認作成コマンドはない。

```bash
authorized=(
  --restore-record "$RUN/restore.json" --restore-record-sha256 "$RESTORE_RECORD_SHA"
  --approval "$RUN/approval.json" --approval-sha256 "$APPROVAL_SHA"
)
python3 -B scripts/kitakyushu/execute_predecision_import.py rehearse \
  "${common[@]}" "${planned[@]}" "${backed[@]}" "${backup_ref[@]}" "${authorized[@]}" \
  --output "$RUN/rehearsal.json"

python3 -B scripts/kitakyushu/execute_predecision_import.py apply \
  "${common[@]}" "${planned[@]}" "${backed[@]}" "${backup_ref[@]}" "${authorized[@]}" \
  --rehearsal "$RUN/rehearsal.json" --rehearsal-sha256 "$REHEARSAL_SHA" \
  --output "$RUN/apply-receipt.json"

python3 -B scripts/kitakyushu/verify_predecision_import.py "${common[@]}" "${planned[@]}" \
  --attempt "$RUN/$PLAN_SHA.apply-attempt.json" --attempt-sha256 "$ATTEMPT_SHA" \
  --output "$RUN/completion.json"
```

`rehearse` は実際にINSERTした後にROLLBACKする。計画生成の読取専用Dry Runとは別工程。
`apply` は開始前に試行記録を排他的に作る。応答消失・ログ出力失敗・タイムアウト時は、
同じファイルを削除したり計画を複製して再実行したりせず、先に独立検証する。
`verified` で完了、`not_registered` または `investigate` なら終了コード2で、復旧判断へ進む。
DB内容を自動で削除・更新・復元する処理はない。

公開前は別にWeb/APIの匿名閲覧、プレビュー経路と出典表示を確認する。
公開候補の出典ラベルは計画とMarkdownに保持するが、既存の議案テーブルに専用ラベル列はない。
会期ページからのPDF間接閲覧は残る。

## テスト

```bash
python3 -B scripts/kitakyushu/test_predecision_import.py
# 手元にある互換イメージを使える場合のみ。固定IDは sha256:<64桁>。
PREDECISION_TEST_IMAGE="$ISOLATED_IMAGE_ID" python3 -B scripts/kitakyushu/test_predecision_import.py
```

単体テストは架空JSON、SQL生成、判定と失敗時の試行記録を確認する。
オプションの実DB試験は、毎回新規コンテナに架空スキーマ・架空データを作る。
既存の開発コンテナを試験対象として指定する方法はない。

### 05-B の実行条件（上記例の変更点）

OSアカウントのホーム直下の `.predecision-import` を運営者専用0700で管理する。
Docker Desktopの実行ファイルを固定し、target.jsonの正規化JSON
（キーソート、UTF-8、区切り空白なし、末尾LF）のSHAを target.sha256 に記録する。
提出者は確認済みの「市長」または「北九州市長」を使う。架空例の提出者は実行用ではない。
承認にはタイムゾーン付き approved_at と expires_at を追加する。運営者が確認した承認ファイルの
SHAを approval.sha256 と approved-<SHA>.sha256 に0600で記録する。前者は現行承認、
後者は事後検証用の履歴。失効時には現行承認を撤去する。進行中の実行と並行して承認を変更しない。
同一OSユーザーが台帳を書き換えられるため、独立した本人認証にはならない。
試行記録は計画の置き場所にかかわらず同ディレクトリの <PLAN_SHA>.apply-attempt.json。
所有者・権限と計画SHAを確認して shasum -a 256 で ATTEMPT_SHA を取得する。
verifyにはこの固定パスと、--approval、--backup-record、--restore-record、--rehearsal
を追加する。試行SHAだけを信頼せず運営者の履歴と結合を照合する。pendingは再試行禁止。
復元比較から所有者・テーブルACLは除く。ロール、列権限、所有権の完全復旧は保証しない。

運営者は同じ固定ディレクトリに空の operator.lock（0600）を用意する。
承認変更・失効時はこの固定ファイルに排他的flockを取得してから現行承認を変更する。
ロックファイル自体は置換しない。登録器は承認検証からDB処理終了まで共有ロックを保持する。

## 最新の実環境検証に基づく訂正（2026-12-09）

以下の条件は、本文中の旧実行例より優先する。

- 提出者の許容値には「北九州市長 武内和久」も含まれる。
- submitted_date は実際のDB列型へ変換した期待値で検証する。
- 有効な同期トリガーがある場合、published_at は
  submitted_date と一致することを検証する。
- 非公開登録では publish_status=draft および
  first_published_at IS NULL を維持する。
- 復元時の比較では列の相対順序と制約順序を正規化し、
  デフォルト式は pg_catalog を検索パスとして比較する。
- 承認変更・失効時は固定の operator.lock に排他ロックを取得する。
- 実登録試行記録の保存先は
  ~/.predecision-import/<PLAN_SHA>.apply-attempt.json である。
- 独立検証器では --approval、--backup-record、
  --restore-record、--rehearsal にパスのみ指定する。
  この4項目の --*-sha256 引数は指定しない。
  ハッシュは試行記録との結合により検証される。
- 独立検証の正式な完了条件は status=verified と終了コード0。
  それ以外の場合は実登録を自動的に再試行しない。
- コード修正後は計画と証跡を再作成し、運営者の再承認を得る。
- ローカルDBへのdraft登録は、Web/APIのアクセス制御検証や
  本番環境への反映・公開を承認するものではない。

検証実績：単体テスト36件、隔離Docker統合テスト8件。
2026年12月定例会の34議案・68解説について、
Dry Run、隔離復元、ROLLBACK予行、実登録、
独立検証が完了した。
