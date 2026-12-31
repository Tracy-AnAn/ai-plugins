#!/usr/bin/env python3
"""校验详细测试步骤文档是否符合 templates/steps-schema.md 的结构契约。

逐份文档检查：一级标题唯一且格式正确、四个必填字段与取值、五个
章节齐全、步骤小节与用例操作步骤一一对应且编号连续、每个步骤
小节有「**验证**」行、测试环境引用的文件真实存在。
给了 case 文件时加对账：case_id、用例标题、所属模块、优先级
与 case 文件一致，步骤数一致。
只读、只报告，不修改任何文件。
退出码：0 全部通过，1 存在校验错误，2 用法或读取失败。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # 跨目录导入不在插件里留 __pycache__
PLUGIN_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PLUGIN_ROOT / "skills" / "testcase" / "scripts"))
from validate_cases import (  # noqa: E402
    CASE_ID_RE,
    ENUM_META,
    META_RE,
    REF_RE,
    SECTION_RE,
    parse_cases,
)

STEPS_HEADING_RE = re.compile(r"^#\s*测试步骤[:：]\s*(\S+)\s*$")
SUBSTEP_RE = re.compile(r"^###\s*步骤\s*(\d+)")
VERIFY_RE = re.compile(r"^\*\*验证\*\*[：:]\s*(\S.*)$")

REQUIRED_META = ("用例标题", "所属模块", "优先级", "来源")
REQUIRED_SECTIONS = ("测试环境", "前置准备", "详细步骤", "清理", "待确认")


def parse_steps_doc(text: str) -> tuple[dict | None, list]:
    """把步骤文档拆成结构。返回 (文档, 解析错误)。

    文档结构：{"id", "line", "meta": [(名, 值, 行号)],
    "sections": {章节名: {"lines": [非空行]}}, "substeps": {序号: {"lines": [...]}}}。
    """
    doc: dict | None = None
    section: str | None = None
    current_sub: int | None = None
    errors: list = []

    for line_no, line in enumerate(text.splitlines(), start=1):
        if line.startswith("####"):
            continue  # 更深层标题当正文
        if line.startswith("###"):
            if doc is not None and section == "详细步骤":
                m = SUBSTEP_RE.match(line)
                if not m:
                    errors.append(
                        f"{line_no}: 步骤小节标题格式非法：「{line}」，应为「### 步骤 N（用例步骤 N：…）」"
                    )
                    current_sub = None
                    continue
                num = int(m.group(1))
                if num in doc["substeps"]:
                    errors.append(f"{line_no}: 步骤小节「{num}」重复")
                    current_sub = None
                    continue
                doc["substeps"][num] = {"lines": []}
                current_sub = num
            continue  # 详细步骤之外的 ### 不参与结构
        if line.startswith("##"):
            current_sub = None
            if doc is None:
                errors.append(f"{line_no}: 二级标题出现在文档之外：「{line}」")
                section = None
                continue
            m = SECTION_RE.match(line)
            if not m:
                errors.append(f"{line_no}: 章节标题格式非法：「{line}」，应为「## 章节名」")
                section = None
                continue
            section = m.group(1)
            if section in doc["sections"]:
                errors.append(f"{line_no}: 章节「{section}」重复")
                section = None
                continue
            doc["sections"][section] = {"lines": []}
            continue
        if line.startswith("#"):
            if doc is not None:
                errors.append(f"{line_no}: 一份文档只放一条用例的详细步骤：「{line}」")
                continue
            m = STEPS_HEADING_RE.match(line)
            if not m:
                errors.append(f"{line_no}: 一级标题必须是「# 测试步骤：<用例编号>」，实际是「{line}」")
                continue
            doc = {"id": m.group(1), "line": line_no, "meta": [], "sections": {}, "substeps": {}}
            section = None
            continue
        if doc is None:
            continue
        stripped = line.strip()
        if not stripped:
            continue
        if section is None:
            m = META_RE.match(line)
            if m:
                doc["meta"].append((m.group(1), m.group(2).strip(), line_no))
            elif line.startswith((" ", "\t")):
                continue  # 缩进续行不参与结构
            else:
                errors.append(f"{line_no}: 字段区混入了正文：「{line}」，字段之外的内容必须放进章节")
            continue
        if section == "详细步骤" and current_sub is not None:
            doc["substeps"][current_sub]["lines"].append(stripped)
        else:
            doc["sections"][section]["lines"].append(stripped)
    return doc, errors


def validate_doc(label: str, doc: dict, cases: dict) -> list:
    where = f"{label}:{doc['id']}"
    errors: list = []

    if not CASE_ID_RE.match(doc["id"]):
        errors.append(
            f"{where}: 编号格式错误：「{doc['id']}」应为 TC-<模块代码>-<三位序号>，模块代码用大写字母或数字"
        )

    names: list = []
    for name, value, line_no in doc["meta"]:
        names.append(name)
        if name not in REQUIRED_META:
            errors.append(f"{where}:{line_no}: 未知字段「{name}」，模板只有这四个字段")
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

    sections = doc["sections"]
    for required in REQUIRED_SECTIONS:
        if required not in sections:
            errors.append(f"{where}: 缺少章节「{required}」")
    for name in sections:
        if name not in REQUIRED_SECTIONS:
            errors.append(
                f"{where}: 未知章节「{name}」，模板只有"
                "「测试环境/前置准备/详细步骤/清理/待确认」五个章节"
            )
    for name in ("测试环境", "前置准备", "清理", "待确认"):
        if name in sections and not sections[name]["lines"]:
            errors.append(f"{where}: 章节「{name}」为空；无内容写「无」")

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

    nums = sorted(doc["substeps"])
    if "详细步骤" in sections and not nums:
        errors.append(f"{where}: 详细步骤没有步骤小节")
    for num in nums:
        lines = doc["substeps"][num]["lines"]
        if not lines:
            errors.append(f"{where}: 步骤小节「{num}」为空")
        elif not any(VERIFY_RE.match(item) for item in lines):
            errors.append(f"{where}: 步骤小节「{num}」缺「**验证**」行")

    if cases:
        case = cases.get(doc["id"])
        if case is None:
            errors.append(f"{where}: case_id 在提供的 case 文件里不存在")
        else:
            meta = {n: v for n, v, _ in doc["meta"]}
            if meta.get("用例标题") != case["title"]:
                errors.append(
                    f"{where}: 用例标题与 case 文件不一致：文档「{meta.get('用例标题')}」，用例「{case['title']}」"
                )
            if meta.get("所属模块") != case["module"]:
                errors.append(
                    f"{where}: 所属模块与 case 文件不一致：文档「{meta.get('所属模块')}」，用例「{case['module']}」"
                )
            if meta.get("优先级") != case["priority"]:
                errors.append(
                    f"{where}: 优先级与 case 文件不一致：文档「{meta.get('优先级')}」，用例「{case['priority']}」"
                )
            expected = list(range(1, len(case["steps"]) + 1))
            if nums != expected:
                errors.append(
                    f"{where}: 步骤小节与用例操作步骤不对应：文档 {nums}，用例 {len(case['steps'])} 步"
                )
    else:
        if nums != list(range(1, len(nums) + 1)):
            errors.append(f"{where}: 步骤小节编号不连续：{nums}")
    return errors


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="校验详细测试步骤文档是否符合 templates/steps-schema.md 的结构契约"
    )
    parser.add_argument("docs", nargs="+", help="待校验的步骤文档，可多个")
    parser.add_argument(
        "--cases", nargs="*", default=[], help="来源 case 文件，用于对账 case_id/标题/模块/优先级/步骤数"
    )
    args = parser.parse_args(argv)

    cases: dict = {}
    for name in args.cases:
        path = Path(name)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"读取失败：{path}: {exc}", file=sys.stderr)
            return 2
        parsed, case_errors = parse_cases(text)
        if case_errors:
            for err in case_errors:
                print(f"FAIL {path}:{err}", file=sys.stderr)
            print(f"FAIL：case 文件「{path}」结构有错，先修用例文件", file=sys.stderr)
            return 1
        for case in parsed:
            meta = {n: v for n, v, _ in case["meta"]}
            steps = case["sections"].get("操作步骤", {}).get("items", [])
            cases[case["id"]] = {
                "title": meta.get("用例标题"),
                "module": meta.get("所属模块"),
                "priority": meta.get("优先级"),
                "steps": [num for num, _, _ in steps],
            }

    all_errors: list = []
    total = 0
    for name in args.docs:
        path = Path(name)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"读取失败：{path}: {exc}", file=sys.stderr)
            return 2
        doc, doc_errors = parse_steps_doc(text)
        all_errors.extend(f"{path}:{err}" for err in doc_errors)
        if doc is None:
            if not doc_errors:
                all_errors.append(f"{path}: 文件里没有步骤文档")
            continue
        all_errors.extend(validate_doc(str(path), doc, cases))
        total += 1

    if all_errors:
        for err in all_errors:
            print(f"FAIL {err}", file=sys.stderr)
        print(f"FAIL：{len(all_errors)} 个问题，{total} 份步骤文档", file=sys.stderr)
        return 1
    print(f"PASS：{total} 份步骤文档符合模板")
    return 0


if __name__ == "__main__":
    sys.exit(main())