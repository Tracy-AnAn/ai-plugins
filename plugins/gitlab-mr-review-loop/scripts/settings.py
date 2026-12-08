#!/usr/bin/env python3
"""项目级设置管理。

配置文件：.claude/mr-loop/settings.local.json（项目私有，应加入 gitignore）。
只保存配置，不保存 token 明文：token_env 记录从哪个环境变量读取。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

SETTINGS_REL = Path(".claude") / "mr-loop" / "settings.local.json"

DEFAULT_SETTINGS = {
    "version": 1,
    "gitlab": {
        "instance": "gitlab.com",
        "url": "https://gitlab.com/api/v4/mcp",
        "token_env": "GITLAB_TOKEN",
    },
    "review": {"effort": "max"},
    "steps": "all",
    "configured": False,
}

VALID_EFFORTS = ("low", "medium", "high", "max")
VALID_INSTANCES = ("gitlab.com", "self-managed")


def settings_path(root: Path | None = None) -> Path:
    return (root or Path.cwd()) / SETTINGS_REL


def load(root: Path | None = None) -> dict:
    path = settings_path(root)
    if not path.exists():
        return json.loads(json.dumps(DEFAULT_SETTINGS))
    return json.loads(path.read_text(encoding="utf-8"))


def save(settings: dict, root: Path | None = None) -> Path:
    path = settings_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def validate(settings: dict, strict_instance: bool = False) -> list[str]:
    """返回问题列表，空列表表示有效。

    strict_instance=True 时才校验实例与 URL 是否匹配，
    避免逐项修改时旧 URL 挡住 instance 的更新。
    """
    problems: list[str] = []
    gl = settings.get("gitlab", {})
    if gl.get("instance") not in VALID_INSTANCES:
        problems.append(f"gitlab.instance 必须是 {', '.join(VALID_INSTANCES)}")
    url = str(gl.get("url", ""))
    if not (url.startswith("https://") or url.startswith("http://")):
        problems.append("gitlab.url 必须以 http:// 或 https:// 开头")
    if strict_instance and gl.get("instance") == "self-managed" and "gitlab.com" in url:
        problems.append("自托管实例的 url 不应指向 gitlab.com")
    token_env = str(gl.get("token_env", ""))
    if not token_env:
        problems.append("gitlab.token_env 不能为空")
    effort = str(settings.get("review", {}).get("effort", ""))
    if effort not in VALID_EFFORTS:
        problems.append(f"review.effort 必须是 {', '.join(VALID_EFFORTS)}")
    return problems


def token_status(settings: dict) -> str:
    """检查 token_env 指向的环境变量是否已设置。不读取值本身。"""
    name = str(settings.get("gitlab", {}).get("token_env", ""))
    if not name:
        return "unset"
    return "set" if os.environ.get(name) else "unset"


def set_value(settings: dict, dotted_key: str, value: str) -> dict:
    """按点分路径写入设置值。"""
    parts = dotted_key.split(".")
    node = settings
    for part in parts[:-1]:
        node = node.setdefault(part, {})
    node[parts[-1]] = value
    return settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="管理项目的 MR 循环设置")
    parser.add_argument("action", choices=["show", "init", "set", "complete", "check", "path"])
    parser.add_argument("--key", default="", help="set 时的点分键，如 gitlab.url")
    parser.add_argument("--value", default="", help="set 时的值")
    parser.add_argument("--root", default=".", help="项目根目录")
    args = parser.parse_args(argv)

    root = Path(args.root)
    path = settings_path(root)

    if args.action == "path":
        print(path)
        return 0

    if args.action == "init":
        if path.exists():
            print(f"已存在：{path}")
        else:
            saved = save(json.loads(json.dumps(DEFAULT_SETTINGS)), root)
            print(f"已创建：{saved}")
        return 0

    if not path.exists():
        print(f"设置文件不存在：{path}。先运行 init。", file=sys.stderr)
        return 2

    settings = load(root)

    if args.action == "show":
        # token 值不回显，只显示其环境变量名与是否已设置。
        shown = json.loads(json.dumps(settings))
        shown["gitlab"]["token_status"] = token_status(settings)
        print(json.dumps(shown, indent=2, ensure_ascii=False))
        return 0

    if args.action == "set":
        if not args.key:
            print("set 需要 --key", file=sys.stderr)
            return 2
        set_value(settings, args.key, args.value)
        problems = validate(settings)
        if problems:
            print("设置无效：" + "；".join(problems), file=sys.stderr)
            return 2
        save(settings, root)
        print(f"已设置 {args.key}")
        return 0

    if args.action == "complete":
        problems = validate(settings, strict_instance=True)
        if problems:
            print("无法完成配置：" + "；".join(problems), file=sys.stderr)
            return 2
        settings["configured"] = True
        save(settings, root)
        print("配置已完成")
        return 0

    problems = validate(settings, strict_instance=True)
    if problems:
        for p in problems:
            print(f"问题：{p}", file=sys.stderr)
        return 1
    if not settings.get("configured"):
        print("提示：settings.local.json 尚未完成配置，请运行 setting 流程。")
    token = token_status(settings)
    print(f"配置有效。token 环境变量 {settings['gitlab']['token_env']}：{token}")
    if token == "unset":
        print("提示：token 未设置。插件不会保存 token 明文，请在环境中提供。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
