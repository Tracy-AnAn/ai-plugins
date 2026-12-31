#!/usr/bin/env python3
"""校验详细测试步骤文档是否符合 templates/steps-schema.md 的结构契约。

逐份文档检查：一级标题唯一且格式正确、四个必填字段与取值、五个
章节齐全、步骤小节与用例操作步骤一一对应且编号连续、每个步骤小节
恰有一个验证块且断言逐条带通道与等待、前置准备条目带自动化路径
标注、测试环境引用的文件真实存在，引用的环境文件带机器读块时顺带
收集入口名并对账（验证通道与自动化入口不得凭空发明），值占位符 <var.键>/<global_var.键>/<model_var.键> 检查语法（旧 <vars.键> 语法废弃报错）。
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
    ITEM_RE,
    META_RE,
    REF_RE,
    SECTION_RE,
    collect_var_placeholders,
    parse_cases,
    parse_env_machine_block,
    validate_env_machine_block,
)

STEPS_HEADING_RE = re.compile(r"^#\s*测试步骤[:：]\s*(\S+)\s*$")
SUBSTEP_RE = re.compile(r"^###\s*步骤\s*(\d+)")
VERIFY_HEADER_RE = re.compile(r"^\*\*验证\*\*[：:]\s*$")
CHANNEL_PREFIX_RE = re.compile(r"^通道[：:]\s*(.*)$")
AUTO_ANN_RE = re.compile(r"^\[自动化[|｜]\s*(\S+?)\]")
MANUAL_ANN_RE = re.compile(r"^\[人工依赖\]")
DATA_KEYWORD = "数据"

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


def parse_prep_items(lines: list) -> list:
    """拆前置准备条目。返回 [(序号, 条目文本, 是否带命令块)]。"""
    items: list = []
    cur: int | None = None
    text = ""
    has_cmd = False
    in_fence = False
    for line in lines:
        if line.startswith("```"):
            if not in_fence and cur is not None:
                has_cmd = True
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = ITEM_RE.match(line)
        if not m:
            continue
        if cur is not None:
            items.append((cur, text, has_cmd))
        cur = int(m.group(1))
        text = m.group(2)
        has_cmd = False
    if cur is not None:
        items.append((cur, text, has_cmd))
    return items


def gather_env_entries(label: str, doc: dict, text: str) -> tuple[set, list]:
    """收集步骤文档可见的环境入口名：引用的环境文件 + 内联机器读块。

    返回 (入口名集合, 错误列表)。环境文件不存在或引用为 URL 时不收集，
    存在性错误由 validate_doc 报。
    """
    errors: list = []
    names: set = set()
    for line in doc["sections"].get("测试环境", {}).get("lines", []):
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
            continue
        try:
            env_text = candidate.read_text(encoding="utf-8")
        except OSError:
            continue
        data, block_errors = parse_env_machine_block(env_text)
        errors.extend(
            f"{label}: 环境文件「{ref}」机器读块：{err}" for err in block_errors
        )
        if data is None:
            continue
        entry_names, structure_errors = validate_env_machine_block(data)
        names.update(entry_names)
        errors.extend(
            f"{label}: 环境文件「{ref}」机器读块：{err}" for err in structure_errors
        )
    data, block_errors = parse_env_machine_block(text)
    errors.extend(f"{label}: 内联机器读块：{err}" for err in block_errors)
    if data is not None:
        entry_names, structure_errors = validate_env_machine_block(data)
        names.update(entry_names)
        errors.extend(f"{label}: 内联机器读块：{err}" for err in structure_errors)
    return names, errors


def validate_doc(label: str, doc: dict, cases: dict, env_entries: set) -> list:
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

    # 前置准备：带命令块不用标；不带的必须标注自动化路径
    for num, text, has_cmd in parse_prep_items(
        sections.get("前置准备", {}).get("lines", [])
    ):
        if has_cmd:
            continue
        m = AUTO_ANN_RE.match(text)
        if m:
            entry = m.group(1)
            if entry != DATA_KEYWORD and entry not in env_entries:
                errors.append(
                    f"{where}: 前置准备 {num} 的自动化入口「{entry}」不是环境入口名；"
                    "在环境机器读块的 entries 里定义它，或用「[自动化|数据]」表示纯数据准备"
                )
            continue
        if MANUAL_ANN_RE.match(text):
            continue
        errors.append(
            f"{where}: 前置准备 {num} 没有命令块，"
            "须标注「[自动化|数据]」「[自动化|<入口名>]」或「[人工依赖]」："
            f"「{text}」"
        )

    # 值占位符语法：三类 <var.键>、<global_var.键> 与 <model_var.键>；旧 <vars.键> 语法废弃
    lines_all: list = []
    for section in doc["sections"].values():
        lines_all.extend(section["lines"])
    for sub in doc["substeps"].values():
        lines_all.extend(sub["lines"])
    _, bad_placeholders = collect_var_placeholders(lines_all)
    for inner in sorted(bad_placeholders):
        if inner.startswith("vars."):
            errors.append(
                f"{where}: 旧占位符语法「<{inner}>」已废弃：全局变量写 <global_var.键>"
                "（值在调用者给的全局变量文件，未提供则回填用例 config yaml），"
                "用例变量写 <var.键>（值在用例 config yaml），"
                "型号变量写 <model_var.键>（值在被测型号的变量列表）"
            )
        else:
            errors.append(
                f"{where}: 占位符「<{inner}>」的键必须 snake_case"
                "（如 <var.mtu_norm>、<global_var.dut_pci_addr>、<model_var.overmtu_stat_name>）"
            )

    nums = sorted(doc["substeps"])
    if "详细步骤" in sections and not nums:
        errors.append(f"{where}: 详细步骤没有步骤小节")
    for num in nums:
        lines = doc["substeps"][num]["lines"]
        if not lines:
            errors.append(f"{where}: 步骤小节「{num}」为空")
            continue
        headers = [i for i, item in enumerate(lines) if VERIFY_HEADER_RE.match(item)]
        if len(headers) != 1:
            if not headers:
                errors.append(
                    f"{where}: 步骤小节「{num}」缺「**验证**」块："
                    "`**验证**：` 单独成行，断言逐条编号写在下面"
                )
            else:
                errors.append(
                    f"{where}: 步骤小节「{num}」验证块只能有一个，实际 {len(headers)} 个"
                )
            continue
        split_at = headers[0]
        if not lines[:split_at]:
            errors.append(f"{where}: 步骤小节「{num}」缺具体操作，只有验证块")
        assertions = lines[split_at + 1:]
        if not assertions:
            errors.append(f"{where}: 步骤小节「{num}」验证块没有断言条目")
        seq: list = []
        for line in assertions:
            m = ITEM_RE.match(line)
            if not m:
                errors.append(
                    f"{where}: 步骤小节「{num}」验证断言必须是编号行：「{line}」"
                )
                continue
            seq.append(int(m.group(1)))
            body = m.group(2)
            cm = CHANNEL_PREFIX_RE.match(body)
            if not cm:
                errors.append(
                    f"{where}: 步骤小节「{num}」验证断言必须以「通道：」开头：「{line}」"
                )
                continue
            channel = cm.group(1).split("；")[0].strip()
            if "等待" not in body and "默认" not in body:
                errors.append(
                    f"{where}: 步骤小节「{num}」验证断言缺「等待：」或「默认」：「{line}」"
                )
            if channel and " " not in channel and "/" not in channel and channel not in env_entries:
                errors.append(
                    f"{where}: 步骤小节「{num}」验证通道「{channel}」不是环境入口名，"
                    "也不是命令式通道；在环境机器读块的 entries 里定义它，或改成完整命令"
                )
        if seq != list(range(1, len(seq) + 1)):
            errors.append(f"{where}: 步骤小节「{num}」验证断言编号不连续：{seq}")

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
        env_entries, entry_errors = gather_env_entries(str(path), doc, text)
        all_errors.extend(entry_errors)
        all_errors.extend(validate_doc(str(path), doc, cases, env_entries))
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