#!/usr/bin/env python3
"""MR 循环状态：读写、去重、停止条件。

状态保存在目标仓库的 .claude/mr-loop/state-<project>-<iid>.json，
应加入 gitignore。本模块不包含任何领域规则。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_STATE_DIR = Path(".claude") / "mr-loop"


def slug(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", value).strip("-") or "repo"


def state_path(project_id: str, iid: int | str, root: Path | None = None) -> Path:
    root = root or Path.cwd()
    return root / DEFAULT_STATE_DIR / f"state-{slug(project_id)}-{iid}.json"


def finding_hash(item: dict) -> str:
    """基于文件+规则+问题计算哈希，同一根因跨轮保持稳定。"""
    basis = "|".join(
        str(item.get(k, "")) for k in ("file", "line", "rule", "problem")
    )
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:16]


def constraints_hash(layers: dict) -> str:
    blob = json.dumps(layers, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def empty_state(project_id: str, iid: int | str, mr_url: str, source_branch: str) -> dict:
    return {
        "mr": {
            "project_id": project_id,
            "iid": iid,
            "url": mr_url,
            "source_branch": source_branch,
        },
        "round": 0,
        "head_sha": "",
        "constraints": {"source": "", "layers": {}, "hash": ""},
        "confirmed": [],
        "manual": [],
        "history": [],
        "updated_at": "",
    }


def load(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"找不到状态文件：{path}")
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, state: dict) -> None:
    state["updated_at"] = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def is_no_progress(state: dict, new_hashes: list[str]) -> bool:
    head = state.get("head_sha", "")
    if not head or not new_hashes:
        return False
    prior = {h for entry in state.get("history", []) if entry.get("head_sha") == head
             for h in entry.get("finding_hashes", [])}
    return bool(prior) and set(new_hashes).issubset(prior)


def max_rounds_reached(state: dict, limit: int) -> bool:
    return int(state.get("round", 0)) >= int(limit)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="管理 MR 循环状态")
    parser.add_argument("action", choices=["init", "show", "record", "stop-check"])
    parser.add_argument("--project-id", default="")
    parser.add_argument("--iid", default="")
    parser.add_argument("--url", default="")
    parser.add_argument("--source-branch", default="")
    parser.add_argument("--root", default=".", help="目标仓库根目录")
    parser.add_argument("--head-sha", default="")
    parser.add_argument("--round", type=int, default=0)
    parser.add_argument("--hashes", nargs="*", default=[])
    parser.add_argument("--max-rounds", type=int, default=5)
    args = parser.parse_args(argv)

    path = state_path(args.project_id or "repo", args.iid or "0", Path(args.root))

    if args.action == "init":
        if path.exists():
            raise SystemExit(f"状态文件已存在：{path}")
        save(path, empty_state(args.project_id, args.iid, args.url, args.source_branch))
        print(path)
        return 0

    state = load(path)

    if args.action == "show":
        print(json.dumps(state, indent=2, ensure_ascii=False))
        return 0

    if args.action == "record":
        state["head_sha"] = args.head_sha or state["head_sha"]
        state["round"] = args.round or state["round"]
        state["history"].append({
            "round": state["round"],
            "head_sha": state["head_sha"],
            "finding_hashes": args.hashes,
        })
        save(path, state)
        print(f"已记录第 {state['round']} 轮")
        return 0

    reasons = []
    if max_rounds_reached(state, args.max_rounds):
        reasons.append("max_rounds")
    if is_no_progress(state, args.hashes):
        reasons.append("no_progress")
    if state.get("manual"):
        reasons.append("manual_pending")
    print(",".join(reasons) if reasons else "continue")
    return 0


if __name__ == "__main__":
    sys.exit(main())
