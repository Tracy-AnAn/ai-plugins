#!/usr/bin/env python3
"""校验测试用例文件是否符合 templates/test-case.md 的模板契约。

逐条用例检查：一级标题格式、编号格式与全局唯一、八个必备字段与取值、
六个章节齐全、操作步骤与预期结果连续编号且条数一致、测试环境引用的
文件真实存在、执行方式与测试框架互相匹配。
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

REQUIRED_META = (
    "用例标题",
    "所属模块",
    "关联需求",
    "用例类型",
    "优先级",
    "执行方式",
    "测试框架",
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
            errors.append(f"{where}:{line_no}: 未知字段「{name}」，模板只有这八个字段")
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

    # 跨字段：执行方式与测试框架互相约束
    values = {name: value for name, value, _ in case["meta"]}
    mode = values.get("执行方式")
    framework = values.get("测试框架")
    if mode == "自动化" and framework is not None and framework not in ("Robot Framework", "pytest"):
        errors.append(
            f"{where}: 执行方式为自动化时，测试框架必须是 Robot Framework 或 pytest，实际是「{framework}」"
        )
    if mode == "手工" and framework is not None and framework != "无":
        errors.append(f"{where}: 执行方式为手工时，测试框架写「无」，实际是「{framework}」")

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

    # 测试环境的「引用：<路径>」必须指向真实存在的文件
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