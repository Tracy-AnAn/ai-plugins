#!/usr/bin/env python3
"""把审查器的 finding 解析为确认/待人工/丢弃，并标注 E2/E1/E0。

读取 `claude -p --output-format json` 的 JSON 输出。不包含任何领域规则：
严重级别和规则引用都来自调用者的约束。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from state import finding_hash

E2_REQUIRED = {"command", "expected"}


def normalize(raw: dict) -> dict:
    out = {
        "id": str(raw.get("id", "")),
        "file": str(raw.get("file", "")),
        "line": raw.get("line", ""),
        "severity": str(raw.get("severity", "")).lower(),
        "rule": str(raw.get("rule", "")),
        "problem": str(raw.get("problem", "")),
        "intent": str(raw.get("intent", "")),
    }
    ev = raw.get("evidence", {}) if isinstance(raw.get("evidence"), dict) else {}
    out["evidence"] = {
        "command": ev.get("command", raw.get("command", "")),
        "expected": ev.get("expected", raw.get("expected", "")),
        "actual": ev.get("actual", raw.get("actual", "")),
        "file_line": bool(ev.get("file_line", raw.get("file_line"))),
    }
    out["reproduced"] = bool(raw.get("reproduced", False))
    out["hash"] = finding_hash(out)
    return out


def classify(item: dict, e1_min_severity: str, rank: dict) -> tuple[str, str]:
    ev = item["evidence"]
    has_cmd = all(str(ev.get(k, "")).strip() for k in E2_REQUIRED)
    if has_cmd and item["reproduced"]:
        return "confirmed", "E2"
    if ev.get("file_line") and item["rule"]:
        if rank.get(item["severity"], 0) >= rank.get(e1_min_severity, 99):
            return "confirmed", "E1"
        return "manual", "E1"
    return "dropped", "E0"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="解析并分类 finding")
    parser.add_argument("input", help="审查器 JSON 文件，用 - 表示标准输入")
    parser.add_argument("--e1-min-severity", default="high")
    parser.add_argument("--output", default="-")
    args = parser.parse_args(argv)

    text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        print(f"JSON 解析失败：{exc}", file=sys.stderr)
        return 2

    raw_findings = data.get("findings", []) if isinstance(data, dict) else data
    if not isinstance(raw_findings, list):
        print("findings 必须是列表", file=sys.stderr)
        return 2

    rank = {"nit": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}
    confirmed, manual, dropped = [], [], []
    seen: set[str] = set()

    for raw in raw_findings:
        if not isinstance(raw, dict):
            continue
        item = normalize(raw)
        bucket, level = classify(item, args.e1_min_severity, rank)
        item["evidence_level"] = level
        if bucket == "dropped":
            item["drop_reason"] = "no-evidence"
            dropped.append(item)
            continue
        if item["hash"] in seen:
            item["drop_reason"] = "duplicate"
            dropped.append(item)
            continue
        seen.add(item["hash"])
        (confirmed if bucket == "confirmed" else manual).append(item)

    result = {
        "confirmed": confirmed,
        "manual": manual,
        "dropped": dropped,
        "counts": {
            "confirmed": len(confirmed),
            "manual": len(manual),
            "dropped": len(dropped),
            "E2": sum(1 for x in confirmed if x["evidence_level"] == "E2"),
            "E1": sum(1 for x in confirmed if x["evidence_level"] == "E1"),
            "E0": len(dropped),
        },
    }
    payload = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output == "-":
        sys.stdout.write(payload)
    else:
        Path(args.output).write_text(payload, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
