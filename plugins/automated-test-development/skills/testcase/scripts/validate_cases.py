#!/usr/bin/env python3
"""校验测试用例文件是否符合 templates/test-case.md 的模板契约。

逐条用例检查：一级标题格式、编号格式与全局唯一、七个必备字段与取值、
六个章节齐全、操作步骤与预期结果连续编号且条数一致、测试环境引用的
文件真实存在，引用的环境文件带机器读块时顺带检查块结构与取值。
只读、只报告，不修改任何文件。
退出码：0 全部通过，1 存在校验错误，2 用法或读取失败。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

CASE_HEADING_RE = re.compile(r"^#\s*测试用例[:：]\s*(\S+)\s*$")
CASE_ID_RE = re.compile(r"^TC-[A-Z0-9]+(?:-[A-Z0-9]+)*-[0-9]{3}$")
META_RE = re.compile(r"^- \*\*(.+?)\*\*[：:]\s*(.*)$")
SECTION_RE = re.compile(r"^##\s+(.+?)\s*$")
ITEM_RE = re.compile(r"^(\d+)[.、]\s*(\S.*)$")
REF_RE = re.compile(r"^引用[：:]\s*(\S+)")
MACHINE_BLOCK_RE = re.compile(r"^```yaml machine[ \t]*\n(.*?)^```[ \t]*$", re.S | re.M)
ENTRY_KINDS = ("web", "api", "cli", "db")
AUTH_REF_RE = re.compile(r"^(?:env|vault):\S+$")
ENTRY_VIA = ("ssh", "local", "serial", "tcp")
ENTRY_ITEM_KEYS = ("name", "kind", "url", "auth", "via", "session")
ANGLE_PH_RE = re.compile(r"<([^<>]{1,60})>")
VAR_CLASSES = ("var", "global_var", "model_var")
VAR_PH_RE = re.compile(r"^(" + "|".join(VAR_CLASSES) + r")\.([a-z][a-z0-9_]*)$")
CLASS_PREFIXES = tuple(f"{cls}." for cls in VAR_CLASSES)

REQUIRED_META = (
    "用例标题",
    "所属模块",
    "关联需求",
    "用例类型",
    "优先级",
    "执行方式",
    "前置条件",
)
ENUM_META = {
    "用例类型": ("功能", "边界", "异常", "性能", "安全", "兼容"),
    "优先级": ("P0", "P1", "P2", "P3"),
    "执行方式": ("手工", "自动化"),
}
REQUIRED_SECTIONS = ("测试环境", "测试数据", "操作步骤", "预期结果", "后置清理", "备注")


def parse_cases(text: str) -> tuple[list, list]:
    """把文件拆成用例块。返回 (用例列表, 解析错误)。

    用例结构：{"id", "line", "meta": [(名, 值, 行号)],
    "sections": {章节名: {"items": [(序号, 文本, 行号)], "lines": [非空行]}}}。
    """
    cases: list = []
    errors: list = []
    cur: dict | None = None
    section: str | None = None

    for line_no, line in enumerate(text.splitlines(), start=1):
        if line.startswith("###"):
            if cur is not None and section is not None:
                cur["sections"][section]["lines"].append(line.strip())
            continue
        if line.startswith("##"):
            if cur is None:
                errors.append(f"{line_no}: 二级标题出现在用例之外：「{line}」")
                section = None
                continue
            m = SECTION_RE.match(line)
            if not m:
                errors.append(f"{line_no}: 章节标题格式非法：「{line}」，应为「## 章节名」")
                section = None
                continue
            section = m.group(1)
            if section in cur["sections"]:
                errors.append(f"{line_no}: 章节「{section}」重复")
                section = None
                continue
            cur["sections"][section] = {"items": [], "lines": []}
            continue
        if line.startswith("#"):
            if cur is not None:
                cases.append(cur)
            cur = None
            section = None
            m = CASE_HEADING_RE.match(line)
            if not m:
                errors.append(
                    f"{line_no}: 一级标题必须是「# 测试用例：<用例编号>」，实际是「{line}」"
                )
                continue
            cur = {"id": m.group(1), "line": line_no, "meta": [], "sections": {}}
            continue
        if cur is None:
            continue
        stripped = line.strip()
        if not stripped:
            continue
        if section is None:
            m = META_RE.match(line)
            if m:
                cur["meta"].append((m.group(1), m.group(2).strip(), line_no))
            elif line.startswith((" ", "\t")):
                continue  # 缩进续行不参与结构
            else:
                errors.append(f"{line_no}: 字段区混入了正文：「{line}」，字段之外的内容必须放进章节")
            continue
        m = ITEM_RE.match(line)
        if m:
            cur["sections"][section]["items"].append((int(m.group(1)), m.group(2), line_no))
        elif META_RE.match(line):
            errors.append(
                f"{line_no}: 字段行出现在「{section}」章节里，字段必须写在所有章节之前"
            )
        # 章节里所有非空行都算内容，不只有编号条目
        cur["sections"][section]["lines"].append(stripped)

    if cur is not None:
        cases.append(cur)
    return cases, errors


def parse_env_machine_block(text: str) -> tuple[object, list]:
    """从环境文件文本提取机器读块。返回 (数据, 错误)。无块 → (None, [])。"""
    blocks = MACHINE_BLOCK_RE.findall(text)
    if not blocks:
        return None, []
    if len(blocks) > 1:
        return None, [f"机器读块只能有一个，实际有 {len(blocks)} 个"]
    try:
        import yaml  # 只有带机器读块才需要；缺库明确报错
    except ImportError:
        return None, ["解析机器读块需要 PyYAML（import yaml 失败）"]
    try:
        data = yaml.safe_load(blocks[0])
    except yaml.YAMLError as exc:
        return None, [f"机器读块不是合法 yaml：{exc}"]
    if data is None:
        return None, ["机器读块内容为空"]
    return data, []


def validate_env_machine_block(data: object) -> tuple[list, list]:
    """校验机器读块结构与取值。返回 (入口名列表, 错误列表)。"""
    errors: list = []
    names: list = []
    if not isinstance(data, dict):
        return [], ["机器读块必须是 yaml 映射，顶层只有 entries 与 driver"]
    unknown = [key for key in data if key not in ("entries", "driver")]
    if unknown:
        errors.append(f"未知顶层键「{'、'.join(unknown)}」，只有 entries 与 driver")
    entries = data.get("entries")
    if not isinstance(entries, list) or not entries:
        errors.append("entries 必须是非空列表")
        entries = []
    kinds = "/".join(ENTRY_KINDS)
    vias = "/".join(ENTRY_VIA)
    for i, item in enumerate(entries, start=1):
        if not isinstance(item, dict):
            errors.append(f"entries 第 {i} 项必须是映射")
            continue
        name = item.get("name")
        if not name or not isinstance(name, str):
            errors.append(f"entries 第 {i} 项缺 name")
        elif name in names:
            errors.append(f"入口名「{name}」重复")
        else:
            names.append(name)
        unknown_keys = [key for key in item if key not in ENTRY_ITEM_KEYS]
        if unknown_keys:
            errors.append(
                f"entries 第 {i} 项（{name}）有未知键「{'、'.join(unknown_keys)}」，"
                f"只有 {'/'.join(ENTRY_ITEM_KEYS)}"
            )
        kind = item.get("kind")
        if kind not in ENTRY_KINDS:
            errors.append(f"entries 第 {i} 项（{name}）kind「{kind}」不在 {kinds} 之内")
        elif kind in ("web", "api") and not item.get("url"):
            errors.append(f"entries 第 {i} 项（{name}）kind 为 {kind}，必须有 url")
        via = item.get("via")
        if kind == "cli" and not via:
            errors.append(f"entries 第 {i} 项（{name}）kind 为 cli，必须带 via（连接方式：{vias}）")
        if via is not None and via not in ENTRY_VIA:
            errors.append(f"entries 第 {i} 项（{name}）via「{via}」不在 {vias} 之内")
        session = item.get("session")
        if session is not None and kind != "cli":
            errors.append(f"entries 第 {i} 项（{name}）只有 cli 入口能带 session")
        elif session is not None and session not in ("interactive", "exec"):
            errors.append(f"entries 第 {i} 项（{name}）session「{session}」不在 interactive/exec 之内")
        auth = item.get("auth")
        if auth is not None and not AUTH_REF_RE.match(str(auth)):
            errors.append(
                f"entries 第 {i} 项（{name}）的 auth「{auth}」必须是引用"
                "（env:变量名 或 vault:路径），不写明文"
            )
    driver = data.get("driver")
    if driver is not None and not isinstance(driver, dict):
        errors.append("driver 必须是映射")
    return names, errors


def collect_var_placeholders(lines: list) -> tuple[dict, set]:
    """从文本行收集值占位符。返回 (按类键集, 非法占位符集)。

    按类键集是 {类名: 键集}，类名有三种：var、global_var、model_var。
    非法含旧语法 <vars.键>（已废弃）与键不是 snake_case 的类占位符。
    """
    keys: dict = {cls: set() for cls in VAR_CLASSES}
    bad: set = set()
    for line in lines:
        for inner in ANGLE_PH_RE.findall(line):
            if inner.startswith("vars."):
                bad.add(inner)
                continue
            m = VAR_PH_RE.match(inner)
            if m:
                keys[m.group(1)].add(m.group(2))
            elif inner.startswith(CLASS_PREFIXES):
                bad.add(inner)
    return keys, bad


def validate_case(label: str, case: dict, seen_ids: dict) -> list:
    where = f"{label}:{case['id']}"
    errors: list = []

    if not CASE_ID_RE.match(case["id"]):
        errors.append(
            f"{where}: 编号格式错误：「{case['id']}」应为 TC-<模块代码>-<三位序号>，模块代码用大写字母或数字"
        )
    elif case["id"] in seen_ids:
        errors.append(f"{where}: 编号重复，首次出现在 {seen_ids[case['id']]}")
    else:
        seen_ids[case["id"]] = f"{label}:{case['line']} 行"

    names: list = []
    for name, value, line_no in case["meta"]:
        names.append(name)
        if name not in REQUIRED_META:
            errors.append(f"{where}:{line_no}: 未知字段「{name}」，模板只有这七个字段")
            continue
        if not value:
            errors.append(f"{where}:{line_no}: 字段「{name}」的值为空，无内容写「无」")
            continue
        if name in ENUM_META:
            choices = "/".join(ENUM_META[name])
            if value not in ENUM_META[name]:
                errors.append(f"{where}:{line_no}: 字段「{name}」的取值「{value}」不在 {choices} 之内")
    for required in REQUIRED_META:
        count = names.count(required)
        if count == 0:
            errors.append(f"{where}: 缺少字段「{required}」")
        elif count > 1:
            errors.append(f"{where}: 字段「{required}」出现 {count} 次")

    sections = case["sections"]
    for required in REQUIRED_SECTIONS:
        if required not in sections:
            errors.append(f"{where}: 缺少章节「{required}」")
    for name in sections:
        if name not in REQUIRED_SECTIONS:
            errors.append(
                f"{where}: 未知章节「{name}」，模板只有"
                "「测试环境/测试数据/操作步骤/预期结果/后置清理/备注」六个章节"
            )
    for name in ("测试环境", "测试数据", "后置清理", "备注"):
        if name in sections and not sections[name]["lines"]:
            errors.append(f"{where}: 章节「{name}」为空；无内容写「无」")

    # 测试环境的「引用：<路径>」必须指向真实存在的文件；文件带机器读块时顺带查块结构
    for line in sections.get("测试环境", {}).get("lines", []):
        m = REF_RE.match(line)
        if not m:
            continue
        ref = m.group(1)
        if ref.startswith(("http://", "https://")):
            continue
        candidate = Path(ref)
        if not candidate.is_absolute():
            candidate = Path(label).parent / ref
        if not candidate.exists():
            errors.append(f"{where}: 测试环境引用的文件不存在：{ref}")
            continue
        try:
            env_text = candidate.read_text(encoding="utf-8")
        except OSError:
            continue
        data, block_errors = parse_env_machine_block(env_text)
        if block_errors or data is None:
            errors.extend(
                f"{where}: 测试环境文件「{ref}」机器读块：{err}" for err in block_errors
            )
            continue
        _, structure_errors = validate_env_machine_block(data)
        errors.extend(
            f"{where}: 测试环境文件「{ref}」机器读块：{err}" for err in structure_errors
        )

    steps = [num for num, _, _ in sections.get("操作步骤", {}).get("items", [])]
    expected = [num for num, _, _ in sections.get("预期结果", {}).get("items", [])]
    for name, nums in (("操作步骤", steps), ("预期结果", expected)):
        if not nums:
            errors.append(f"{where}: 章节「{name}」没有编号条目")
            continue
        if nums != list(range(1, len(nums) + 1)):
            errors.append(f"{where}: 章节「{name}」编号不连续：{nums}")
    if steps and expected and len(steps) != len(expected):
        errors.append(f"{where}: 预期结果与操作步骤条数不一致：预期 {len(expected)} 条，步骤 {len(steps)} 条")
    return errors


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="校验测试用例文件是否符合 templates/test-case.md 的模板契约"
    )
    parser.add_argument("files", nargs="+", help="待校验的用例 markdown 文件，可多个")
    args = parser.parse_args(argv)

    all_errors: list = []
    seen_ids: dict = {}
    total = 0
    for name in args.files:
        path = Path(name)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"读取失败：{path}: {exc}", file=sys.stderr)
            return 2
        cases, errors = parse_cases(text)
        all_errors.extend(f"{path}:{err}" for err in errors)
        if not cases and not errors:
            all_errors.append(f"{path}: 文件里没有用例")
        for case in cases:
            all_errors.extend(validate_case(str(path), case, seen_ids))
        total += len(cases)

    if all_errors:
        for err in all_errors:
            print(f"FAIL {err}", file=sys.stderr)
        print(f"FAIL：{len(all_errors)} 个问题，{total} 条用例", file=sys.stderr)
        return 1
    print(f"PASS：{total} 条用例符合模板")
    return 0


if __name__ == "__main__":
    sys.exit(main())