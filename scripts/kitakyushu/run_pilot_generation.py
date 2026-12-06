"""初回のAPI試験生成を1件に限定する。

通常実行はオフライン確認のみ。
実通信には明示的な承認と非表示のキー入力が必要。
"""

from pathlib import Path
from datetime import datetime
from decimal import Decimal
from getpass import getpass, GetPassWarning
import argparse
import hashlib
import http.client
import warnings
import json
import ssl
import os
import re

from prepare_api_payloads import build_plan
from prepare_generation_requests import (
    build_requests,
    assemble_response
)
from validate_contents import validate


SLUG = "2026-09-80"
LEVEL = "normal"

HOST = "api.openai.com"
ENDPOINT = "/v1/responses"

MAX_RESPONSE_BYTES = 2000000

SINGLE_ESTIMATE_LIMIT = Decimal("0.10")


def require(condition, message):

    if not condition:
        raise ValueError(message)


def sha256(path):

    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def load(path):

    return json.loads(
        Path(path).read_text(encoding="utf-8")
    )


def save_new(path, data):

    fd = os.open(
        path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600
    )

    with os.fdopen(fd, "w", encoding="utf-8") as f:

        json.dump(
            data, f,
            ensure_ascii=False,
            indent=2
        )


def preflight(requests_path, plan_path, reference_path):

    requests = load(requests_path)
    saved_plan = load(plan_path)
    reference = load(reference_path)

    require(
        sha256(requests_path)
        == saved_plan["source_requests_sha256"],
        "生成準備データのハッシュ不一致"
    )

    package_path = Path(requests["source_package"])

    require(
        sha256(package_path)
        == requests["source_package_sha256"],
        "根拠パッケージのハッシュ不一致"
    )

    require(
        sha256(package_path)
        == reference["source_package_sha256"],
        "試験解説の根拠不一致"
    )

    package = load(package_path)

    require(
        build_requests(package) == requests["requests"],
        "生成リクエストの再構築結果不一致"
    )

    rebuilt = build_plan(requests)

    for key, value in rebuilt.items():

        require(
            saved_plan.get(key) == value,
            "API計画の再構築結果不一致"
        )

    request = next(
        r for r in requests["requests"]
        if r["slug"] == SLUG
        and r["difficulty_level"] == LEVEL
    )

    planned = next(
        r for r in rebuilt["records"]
        if r["slug"] == SLUG
        and r["difficulty_level"] == LEVEL
    )

    record = next(
        r for r in package["records"]
        if r["slug"] == SLUG
    )

    require(
        record["metadata"]["publish_status"] == "draft",
        "公開済み議案は対象外"
    )

    require(
        Decimal(planned["estimated_cost_usd"])
        <= SINGLE_ESTIMATE_LIMIT,
        "初回試験の概算予算超過"
    )

    payload = planned["payload"]

    require(
        payload["model"] == "gpt-6.1-terra",
        "モデル不一致"
    )

    require(
        payload["max_output_tokens"] == 2000,
        "最大出力トークン数不一致"
    )

    require(
        payload["store"] is False
        and payload["stream"] is False,
        "API設定不一致"
    )

    require(
        "tools" not in payload,
        "外部ツールは禁止"
    )

    baseline = next(
        r for r in reference["records"]
        if r["slug"] == SLUG
        and r["difficulty_level"] == "hard"
    )

    return {
        "record": record,
        "request": request,
        "planned": planned,
        "baseline": baseline
    }


def decode_response(raw):

    require(
        raw.get("status") == "completed",
        "不完全または失敗したAPI応答"
    )

    require(
        not raw.get("error"),
        "API応答にエラーあり"
    )

    texts = []

    for item in raw["output"]:

        if item["type"] == "reasoning":
            continue

        require(
            item["type"] == "message",
            "想定外の応答形式"
        )

        for part in item["content"]:

            require(
                part["type"] != "refusal",
                "生成が拒否された"
            )

            require(
                part["type"] == "output_text",
                "想定外の出力形式"
            )

            texts.append(part["text"])

    require(
        len(texts) == 1,
        "JSON応答の欠落または重複"
    )

    response = json.loads(texts[0])

    require(
        isinstance(response, dict),
        "JSON応答がオブジェクトではない"
    )

    for field in ("title", "summary", "body"):

        text = response.get(field)

        require(
            isinstance(text, str),
            "文章フィールドの型不正"
        )

        require(
            not re.search(r"https?://|<[^>]+>", text),
            "文章内のURL・HTMLは許可しない"
        )

    return response


def review_response(context, raw):

    response = decode_response(raw)

    draft = assemble_response(
        context["record"],
        context["request"],
        response
    )

    # 既存詳細版をテスト用の比較データとして使用。
    # 保存するのは今回生成した通常版だけ。

    checks = validate(
        {
            "records": [context["record"]],
            "automatic_publish": False
        },
        {
            "records": [
                draft, context["baseline"]
            ],
            "database_import_authorized": False,
            "automatic_publish": False
        }
    )

    require(
        len(checks) == 2,
        "構造検証に失敗"
    )

    return draft


def send_once(payload, api_key):

    raise RuntimeError("API送信は現在の運用方針により禁止されています。")
    connection = http.client.HTTPSConnection(
        HOST,
        timeout=120,
        context=ssl.create_default_context()
    )

    try:

        connection.request(
            "POST",
            ENDPOINT,
            body=json.dumps(
                payload,
                ensure_ascii=False
            ).encode("utf-8"),
            headers={
                "Authorization": "Bearer " + api_key,
                "Content-Type": "application/json"
            }
        )

        response = connection.getresponse()

        require(
            response.status == 200,
            f"API HTTP status: {response.status}"
        )

        body = response.read(MAX_RESPONSE_BYTES + 1)

        require(
            len(body) <= MAX_RESPONSE_BYTES,
            "応答サイズ上限超過"
        )

        return json.loads(body)

    finally:
        connection.close()


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--requests", required=True)
    parser.add_argument("--plan", required=True)
    parser.add_argument("--reference", required=True)

    parser.add_argument(
        "--send",
        action="store_true"
    )

    args = parser.parse_args()

    if args.send:
        raise SystemExit("API送信は現在の運用方針により禁止されています。")

    context = preflight(
        args.requests,
        args.plan,
        args.reference
    )

    planned = context["planned"]

    print("生成対象:", SLUG, LEVEL)
    print("モデル:", planned["payload"]["model"])
    print("概算費用: $" + planned["estimated_cost_usd"])
    print("最大出力:", planned["max_output_tokens"])
    print("通信回数上限: 1回")

    if not args.send:

        print("オフライン確認: OK")
        print("API通信: なし")
        return

    directory = Path(args.requests).resolve().parent

    attempt = directory / (
        "initial-live-80-normal.attempt.json"
    )

    result_path = directory / (
        "initial-live-80-normal.result.json"
    )

    require(
        not attempt.exists()
        and not result_path.exists(),
        "初回試験は既に実行済み、または試行済み"
    )

    print("API利用料金が発生する可能性があります。")
    print("管理画面で利用上限を確認してください。")

    require(
        input("実行する場合は SEND ONE と入力: ")
        == "SEND ONE",
        "実行を中止しました"
    )

    with warnings.catch_warnings():

        warnings.simplefilter("error", GetPassWarning)

        api_key = getpass(
            "OpenAI APIキー（画面には表示されません）: "
        ).strip()

    require(
        api_key.startswith("sk-")
        and api_key.isascii()
        and not any(c.isspace() for c in api_key),
        "APIキーの形式を確認してください"
    )

    # 通信前に試行記録を保存する。
    # タイムアウト時などの重複実行を防ぐ。

    save_new(attempt, {
        "created_at":
            datetime.now().astimezone().isoformat(),
        "slug": SLUG,
        "difficulty_level": LEVEL,
        "status": "attempt_started",
        "plan_sha256": sha256(args.plan),
        "automatic_retry": False
    })

    try:

        raw = send_once(
            planned["payload"],
            api_key
        )

        draft = review_response(context, raw)

        usage = raw["usage"]

        input_tokens = usage["input_tokens"]
        output_tokens = usage["output_tokens"]

        require(
            type(input_tokens) is int
            and input_tokens >= 0
            and type(output_tokens) is int
            and output_tokens >= 0,
            "トークン使用量の形式不正"
        )

        cost = (
            Decimal(input_tokens)
            + Decimal(output_tokens) * 5
        ) / Decimal(1000000)

        save_new(result_path, {
            "schema_version": 1,
            "status": "live_draft_pending_review",
            "model": raw["model"],
            "response_id": raw["id"],
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "estimated_standard_cost_usd": str(cost),
            "records": [draft],
            "semantic_review_completed": False,
            "database_import_authorized": False,
            "automatic_publish": False
        })

        print("API応答の構造検証: OK")
        print("入力トークン:", input_tokens)
        print("出力トークン:", output_tokens)
        print("料金概算: $" + str(cost))
        print("下書き保存先:", result_path)
        print("DB登録・公開: 未実施")

    except Exception as error:

        print("処理停止:", type(error).__name__)
        print("API側で課金された可能性があります。")
        print("利用状況を確認し、自動再実行しないでください.")

        raise SystemExit(1)

    finally:
        del api_key


if __name__ == "__main__":
    main()
