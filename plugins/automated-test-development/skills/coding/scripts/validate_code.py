#!/usr/bin/env python3
"""校验生成的 robot 套件是否符合 skills/coding/SKILL.md 的结构契约。

逐个 robot 文件做纯文本结构对账（不 import robot framework）：文件名带
用例编号（沿用 good-/bad- 前缀的 fixture 命名惯例，编号在文件名里即可）；
一份文件恰一个测试；测试名或 tags 带编号与优先级（P0/P1/P2/P3）；
${键} 引用在提供的变量文件键里闭合（--vars 平铺 yaml，可多份）；
Settings 的 Resource/Variables 引用相对本文件存在。--dryrun 在环境有
robot 时逐文件跑 robot --dryrun，非零计错；没有 robot 只提示不失败。
只读、只报告，不修改任何文件。
退出码：0 全部通过，1 存在校验错误，2 用法或读取失败。
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

sys.dont_write_bytecode = True  # 跨目录导入不在插件里留 __pycache__
PLUGIN_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PLUGIN_ROOT / "skills" / "testcase" / "scripts"))
from validate_cases import CASE_ID_RE  # noqa: E402

# 文件名对账查「编号在文件名里」，沿用 good-/bad- 前缀的 fixture 命名惯例，
# 去锚后搜索；编号语法仍单源自 validate_cases 的 CASE_ID_RE
CASE_ID_IN_NAME_RE = re.compile(CASE_ID_RE.pattern.strip("^$"))

SECTION_RE = re.compile(r"^\*{3}.*\*{3}$")
TESTS_SECTION = "***TestCases***"
SETTINGS_SECTION = "***Settings***"
VAR_REF_RE = re.compile(r"\$\{([a-z][a-z0-9_]*)\}")
RESOURCE_RE = re.compile(r"^(Resource|Variables)\s{2,}(\S+)")
PRIORITIES = ("P0", "P1", "P2", "P3")


def load_vars_keys(paths: list) -> set | None:
    """读入 --vars 的平铺变量文件，返回键的并集；读不了返回 None（退出 2）。"""
    if paths and yaml is None:
        print("变量文件闭合校验需要 PyYAML，环境未安装", file=sys.stderr)
        return None
    keys: set = set()
    for name in paths:
        path = Path(name)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"读取失败：{path}: {exc}", file=sys.stderr)
            return None
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            print(f"解析失败：{path}: {exc}", file=sys.stderr)
            return None
        if not isinstance(data, dict):
            print(f"变量文件必须是顶层平铺的键值映射：{path}", file=sys.stderr)
            return None
        keys |= set(data)
    return keys


def split_robot(text: str) -> tuple[list, list, bool]:
    """把 robot 文件拆成 (Settings 行, 测试块列表, 有无 Test Cases 章节)。

    测试块 = {"name": 顶格行, "lines": [其后的缩进行]}；顶格非空行即测试名。
    """
    settings: list = []
    tests: list = []
    has_tests_section = False
    section: str | None = None
    cur: dict | None = None
    for line in text.splitlines():
        if SECTION_RE.match(line):
            section = line.strip().replace(" ", "")
            cur = None
            if section == TESTS_SECTION:
                has_tests_section = True
            continue
        if line.startswith((" ", "\t")) or not line.strip():
            if cur is not None:
                cur["lines"].append(line)
            elif section == SETTINGS_SECTION:
                settings.append(line)
            continue
        if section == SETTINGS_SECTION:
            settings.append(line)
        elif section == TESTS_SECTION:
            cur = {"name": line, "lines": []}
            tests.append(cur)
        else:
            cur = None
    return settings, tests, has_tests_section


def tags_line(block: dict) -> str | None:
    """取测试块的 [Tags] 行；没有返回 None。"""
    for line in block["lines"]:
        if line.strip().startswith("[Tags]"):
            return line
    return None


def validate_robot(path: Path, text: str, vars_keys: set) -> list:
    """对一个 robot 文件做结构对账。返回错误列表（不带 FAIL 前缀）。"""
    errors: list = []
    where = str(path)
    stem = path.stem
    id_match = CASE_ID_IN_NAME_RE.search(stem)
    if not id_match:
        errors.append(f"{where}: 文件名须为 <用例编号>.robot，实际 {stem}")
    settings, tests, has_tests_section = split_robot(text)
    if not has_tests_section:
        errors.append(f"{where}: 缺 *** Test Cases *** 章节")
    else:
        if len(tests) != 1:
            errors.append(f"{where}: 一份文件恰一个测试，实际 {len(tests)} 个")
        id_missing = False
        prio_missing = False
        for block in tests:
            tags = tags_line(block)
            scope = block["name"] + (f"\n{tags}" if tags else "")
            if id_match and id_match.group(0) not in scope:
                id_missing = True
            if tags is None or not any(p in tags.split() for p in PRIORITIES):
                prio_missing = True
        if id_missing:
            errors.append(f"{where}: 测试名或 tags 缺用例编号 {stem}")
        if prio_missing:
            errors.append(f"{where}: tags 缺优先级（P0/P1/P2/P3）")
    for key in sorted(set(VAR_REF_RE.findall(text)) - vars_keys):
        errors.append(f"{where}: 变量「${{{key}}}」未在提供的变量文件里闭合")
    for line in settings:
        ref_match = RESOURCE_RE.match(line.strip())
        if ref_match and not (path.parent / ref_match.group(2)).exists():
            errors.append(f"{where}: 引用的文件不存在：{ref_match.group(2)}")
    return errors


def dryrun_file(path: Path) -> list:
    """跑 robot --dryrun 并转发输出。返回错误列表（零退出码时为空）。"""
    proc = subprocess.run(
        ["robot", "--dryrun", str(path)], capture_output=True, text=True, encoding="utf-8"
    )
    if proc.stdout:
        print(proc.stdout, end="")
    if proc.stderr:
        print(proc.stderr, end="", file=sys.stderr)
    if proc.returncode != 0:
        return [f"{path}: robot --dryrun 未通过（退出码 {proc.returncode}）"]
    return []


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验生成的 robot 套件的结构契约")
    parser.add_argument("robots", nargs="+", help="待校验的 robot 文件，可多个")
    parser.add_argument(
        "--cases", nargs="*", default=[], help="来源 case 文件（预留逐用例对账，本版结构对账未消费）"
    )
    parser.add_argument(
        "--vars",
        dest="vars_files",
        action="append",
        default=[],
        help="变量文件（平铺 yaml），可多次给出，键取并集",
    )
    parser.add_argument(
        "--dryrun", action="store_true", help="环境有 robot 时逐文件跑 robot --dryrun"
    )
    args = parser.parse_args(argv)

    vars_keys = load_vars_keys(args.vars_files)
    if vars_keys is None:
        return 2

    use_dryrun = args.dryrun
    if use_dryrun and shutil.which("robot") is None:
        print("未 dryrun：环境没有 robot", file=sys.stderr)
        use_dryrun = False

    all_errors: list = []
    total = 0
    for name in args.robots:
        path = Path(name)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"读取失败：{path}: {exc}", file=sys.stderr)
            return 2
        all_errors.extend(validate_robot(path, text, vars_keys))
        if use_dryrun:
            all_errors.extend(dryrun_file(path))
        total += 1

    if all_errors:
        for err in all_errors:
            print(f"FAIL {err}", file=sys.stderr)
        print(f"FAIL：{len(all_errors)} 个问题，{total} 个 robot 文件", file=sys.stderr)
        return 1
    print(f"PASS：{total} 个 robot 文件通过结构对账")
    return 0


if __name__ == "__main__":
    sys.exit(main())
