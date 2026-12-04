"""OpenAI API送信用データのオフライン準備。

ネットワーク通信・APIキー取得・DB登録は行わない。
料金は概算であり、実際の請求上限を保証しない。
"""

from pathlib import Path
from decimal import Decimal
import argparse
import json
import re

MODEL = "gpt-6.1-terra"

INPUT_PRICE = Decimal("1.00")
OUTPUT_PRICE = Decimal("5.00")
PRICE_DATE = "2026-12-04"

MAX_OUTPUT = {
    "normal": 2000,
    "hard": 4000
}

MAX_INPUT_BYTES = 100000

PILOT_ESTIMATE_LIMIT = Decimal("1.00")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def build_payload(request):

    slug = request["slug"]
    level = request["difficulty_level"]

    require(
        re.fullmatch(
            r"2026-09-(?:member-)?[0-9]+",
            slug
        ) is not None,
        "未対応の議案ID"
    )

    require(
        slug != "2026-09-114",
        "既存公開議案の保護"
    )

    require(
        level in MAX_OUTPUT,
        "未対応の解説区分"
    )

    require(
        request.get("generation_authorized") is False
        and request.get("automatic_publish") is False,
        "未承認状態を維持してください"
    )

    schema = {
        "type": "object",
        "properties": {
            "slug": {
                "type": "string",
                "enum": [slug]
            },
            "difficulty_level": {
                "type": "string",
                "enum": [level]
            },
            "title": {"type": "string"},
            "summary": {"type": "string"},
            "body": {"type": "string"},
            "evidence_urls": {
                "type": "array",
                "items": {
                    "type": "string",
                    "enum": request["input"][
                        "allowed_source_urls"
                    ]
                }
            },
            "unconfirmed_points": {
                "type": "array",
                "items": {"type": "string"}
            }
        },
        "additionalProperties": False
    }

    schema["required"] = list(schema["properties"])

    user_input = json.dumps({
        "slug": slug,
        "difficulty_level": level,
        "evidence": request["input"]
    }, ensure_ascii=False)

    payload = {
        "model": MODEL,
        "instructions": request["system_instruction"],
        "input": user_input,
        "reasoning": {"effort": "low"},
        "max_output_tokens": MAX_OUTPUT[level],
        "store": False,
        "stream": False,
        "service_tier": "default",
        "text": {
            "format": {
                "type": "json_schema",
                "name": "bill_explanation",
                "strict": True,
                "schema": schema
            }
        }
    }

    size = len(json.dumps(
        payload,
        ensure_ascii=False
    ).encode("utf-8"))

    require(
        size <= MAX_INPUT_BYTES,
        "入力サイズ上限超過"
    )

    # UTF-8バイト数を使った余裕のある概算。
    # 実際のトークン数・請求上限ではない。

    estimated_input = size + 2048

    estimate = (
        Decimal(estimated_input) * INPUT_PRICE
        + Decimal(MAX_OUTPUT[level]) * OUTPUT_PRICE
    ) / Decimal(1000000)

    return {
        "slug": slug,
        "difficulty_level": level,
        "payload": payload,
        "input_bytes": size,
        "estimated_input_tokens": estimated_input,
        "max_output_tokens": MAX_OUTPUT[level],
        "estimated_cost_usd": str(estimate),
        "generation_authorized": False
    }


def build_plan(data):

    require(
        data.get("generation_authorized") is False
        and data.get("automatic_publish") is False,
        "未承認状態を維持してください"
    )

    require(
        1 <= len(data["requests"]) <= 8,
        "先行試験は最大8コンテンツ"
    )

    records = [
        build_payload(request)
        for request in data["requests"]
    ]

    keys = {
        (r["slug"], r["difficulty_level"])
        for r in records
    }

    require(
        len(keys) == len(records),
        "生成対象の重複"
    )

    cost = sum(
        Decimal(r["estimated_cost_usd"])
        for r in records
    )

    require(
        cost <= PILOT_ESTIMATE_LIMIT,
        "試験生成の概算予算超過"
    )

    return {
        "schema_version": 1,
        "status": "offline_api_plan",
        "model": MODEL,
        "price_date": PRICE_DATE,
        "estimated_cost_usd": str(cost),
        "estimate_is_not_billing_cap": True,
        "initial_live_request_limit": 1,
        "automatic_retry": False,
        "generation_authorized": False,
        "automatic_publish": False,
        "records": records
    }


def main():

    parser = argparse.ArgumentParser()
    parser.add_argument("--requests", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    data = json.loads(
        Path(args.requests).read_text(encoding="utf-8")
    )

    plan = build_plan(data)

    with Path(args.output).open("x", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)

    print("オフライン準備完了")
    print("概算費用:", plan["estimated_cost_usd"], "USD")
    print("API通信: なし")


if __name__ == "__main__":
    main()
