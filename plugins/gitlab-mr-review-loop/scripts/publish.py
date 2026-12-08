#!/usr/bin/env python3
"""根据分类后的 finding 组装 MR 评论正文。

只生成预览，不连接 GitLab。发布是由 agent 通过 MCP 执行的另一个动作，
且必须经过确认。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

FIVE_PARTS = ("severity", "location", "rule", "problem", "suggestion", "verification")
PART_LABELS = {
    "severity": "级别",
    "location": "位置",
    "rule": "规则",
    "problem": "问题",
    "suggestion": "建议",
    "verification": "验证",
}


def render(item: dict) -> str:
    lines = [f"- [{item.get('severity', '').upper()} / {item.get('evidence_level', '')}] {item.get('id', '')}"]
    for key in FIVE_PARTS:
        value = item.get(key, "") or item.get("evidence", {}).get(key, "")
        if value:
            lines.append(f"  - {PART_LABELS[key]}：{value}")
    if item.get("evidence_level") == "E2":
        lines.append(f"  - 复现：`{item.get('evidence', {}).get('command', '')}`")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成 MR 评论预览")
    parser.add_argument("input", help="findings JSON 文件，用 - 表示标准输入")
    parser.add_argument("--output", default="-")
    args = parser.parse_args(argv)

    text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
    data = json.loads(text)
    reruns = data.get("evidence_reruns", {})

    confirmed = [x for x in data.get("confirmed", [])
                 if not reruns.get(x.get("hash", x.get("id", "")), {}).get("disproved")]
    manual = data.get("manual", [])
    dropped = data.get("dropped", [])
    disproved = sum(1 for outcome in reruns.values() if outcome.get("disproved"))

    # 证据重跑之后重新计数，让正文反映实际存活的内容。
    e2 = sum(1 for x in confirmed if x.get("evidence_level") == "E2")
    e1 = sum(1 for x in confirmed if x.get("evidence_level") == "E1")

    parts = ["## 审查结果", "",
             f"确认 {len(confirmed)} 条（E2 {e2} / E1 {e1}）。"
             f"待人工 {len(manual)} 条。丢弃 {len(dropped) + disproved} 条"
             f"（其中 {disproved} 条被重跑证伪）。", ""]
    if confirmed:
        parts += ["### 确认问题", ""]
        parts += [render(x) for x in confirmed]
        parts.append("")
    if manual:
        parts += ["### 需要人工判断", ""]
        parts += [render(x) for x in manual]
        parts.append("")
    parts += ["---", "仅为预览，尚未向 MR 发布任何内容。"]

    payload = "\n".join(parts) + "\n"
    if args.output == "-":
        sys.stdout.write(payload)
    else:
        Path(args.output).write_text(payload, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
