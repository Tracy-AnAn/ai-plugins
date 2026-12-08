#!/usr/bin/env python3
"""在当前工作树上重跑 finding 的复现命令。

只有命令非零退出、且输出显示失败破坏了所述意图时，finding 才算 E2。
本脚本只执行，绝不修改源码、发布到 GitLab 或推断预期行为。
"""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

DESTRUCTIVE = ("force-push", "deploy", "rm -rf", "kubectl delete", "terraform destroy")


def is_destructive(command: str) -> bool:
    low = command.lower()
    return any(token in low for token in DESTRUCTIVE)


def run_one(command: str, cwd: Path, timeout: int) -> dict:
    if is_destructive(command):
        return {"command": command, "status": "skipped", "reason": "destructive"}
    try:
        proc = subprocess.run(
            shlex.split(command),
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"command": command, "status": "error", "reason": str(exc)}
    return {
        "command": command,
        "status": "ran",
        "returncode": proc.returncode,
        "stdout": proc.stdout[-4000:],
        "stderr": proc.stderr[-4000:],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="重跑证据命令")
    parser.add_argument("input", help="parse_findings.py 输出的 JSON，用 - 表示标准输入")
    parser.add_argument("--cwd", default=".", help="目标仓库根目录")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--output", default="-")
    args = parser.parse_args(argv)

    text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
    data = json.loads(text)
    root = Path(args.cwd)

    results = {}
    for item in data.get("confirmed", []):
        if item.get("evidence_level") != "E2":
            continue
        command = item.get("evidence", {}).get("command", "")
        if not command:
            continue
        outcome = run_one(command, root, args.timeout)
        # 升降级必须显式：现在能通过的命令说明该 finding 被证伪。
        outcome["disproved"] = outcome.get("status") == "ran" and outcome.get("returncode") == 0
        results[item.get("hash", item.get("id", ""))] = outcome

    data["evidence_reruns"] = results
    payload = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if args.output == "-":
        sys.stdout.write(payload)
    else:
        Path(args.output).write_text(payload, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
