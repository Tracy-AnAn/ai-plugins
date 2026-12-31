#!/usr/bin/env python3
"""校验用例配置文件是否符合 templates/config-schema.md 的结构契约。

逐个配置文件检查：类型在支持范围内（json/yaml/toml）、文件可解析、
四个必填键齐全（case_id/module/title/params）、params 是非空映射、
没有多余顶层键、待定值写 null（「待定」字符串占位报错）。
给了 case 文件时加对账：case_id 存在，title 与 module 和 case 文件
一致。给了 steps 文档与 case 文件时对账值占位符：<var.键> 必须能在
本配置 params 取到；<global_var.键> 在提供了全局变量文件时必须在
文件键里（且不重复写进 params），未提供时必须回填进 params。
全局变量文件为变量列表结构（键顶层平铺，不包 params 壳——列表的运行副本
由 robot --variablefile 加载，结构见 skills/testcase/templates/var-list.md）。
<model_var.键> 在提供型号变量列表时对账声明（键须在列表里），未提供不对账；值不进 config（运行副本 profiles/<型号>.yaml）。
只读、只报告，不修改任何文件。
退出码：0 全部通过，1 存在校验错误，2 用法或读取失败。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python 3.10 及以下没有 tomllib
    tomllib = None

try:
    import yaml
except ImportError:
    yaml = None

# 用例结构解析复用 testcase skill 的唯一实现，不另抄一份
sys.dont_write_bytecode = True  # 跨目录导入不在插件里留 __pycache__
PLUGIN_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PLUGIN_ROOT / "skills" / "testcase" / "scripts"))
sys.path.insert(0, str(PLUGIN_ROOT / "skills" / "steps" / "scripts"))
from validate_cases import collect_var_placeholders, parse_cases  # noqa: E402
from validate_steps import parse_steps_doc  # noqa: E402

SUPPORTED = {".json": "json", ".yaml": "yaml", ".yml": "yaml", ".toml": "toml"}
REQUIRED_KEYS = ("case_id", "module", "title", "params")


def parse_config(text: str, suffix: str) -> tuple[object, str | None]:
    """按扩展名解析配置内容。返回 (数据, 错误说明)。"""
    fmt = SUPPORTED.get(suffix.lower())
    if fmt is None:
        return None, "不支持的配置格式，只支持 json/yaml/toml"
    try:
        if fmt == "json":
            return json.loads(text), None
        if fmt == "yaml":
            if yaml is None:
                return None, "yaml 校验需要 PyYAML，环境未安装"
            return yaml.safe_load(text), None
        if tomllib is None:
            return None, "toml 校验需要 Python 3.11+ 的 tomllib"
        return tomllib.loads(text), None
    except Exception as exc:  # 各解析器异常类型不同，统一转错误文本
        return None, f"解析失败：{exc}"


def report_bad_placeholders(path: Path, bad: set) -> None:
    """非法占位符逐条报错；case 与 steps 两个收集点共用一份消息。"""
    for inner in sorted(bad):
        print(
            f"FAIL {path}: 非法占位符「<{inner}>」：旧 <vars.键> 语法废弃"
            "（全局变量写 <global_var.键>，用例变量写 <var.键>，型号变量写 <model_var.键>），或类占位符键需 snake_case",
            file=sys.stderr,
        )


def read_flat_var_file(path: Path, label: str) -> set | None:
    """读取顶层平铺的变量列表（全局/型号列表同一形状）。返回键集。

    读不了或结构非法时打印原因并返回 None，由调用方退出 2。
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"读取失败：{path}: {exc}", file=sys.stderr)
        return None
    if yaml is None:
        print(f"{label}校验需要 PyYAML，环境未安装", file=sys.stderr)
        return None
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        print(f"解析失败：{path}: {exc}", file=sys.stderr)
        return None
    if not isinstance(data, dict) or not data:
        print(f"{label}必须是顶层平铺的键值映射：{path}", file=sys.stderr)
        return None
    if "params" in data and isinstance(data["params"], dict):
        print(
            f"{label}必须顶层平铺，不要包 params 壳"
            "（列表的运行副本由 robot --variablefile 加载，壳会让用例取不到值，"
            f"结构见 skills/testcase/templates/var-list.md）：{path}",
            file=sys.stderr,
        )
        return None
    return set(data)


def validate_config(
    label: str,
    data: dict,
    cases: dict,
    var_keys: set,
    global_keys: set,
    global_file_keys: set | None,
    model_keys: set,
    model_file_keys: set | None,
) -> list:
    where = label
    errors: list = []
    for key in REQUIRED_KEYS:
        if key not in data:
            errors.append(f"{where}: 缺少必填键「{key}」")
    for key in data:
        if key not in REQUIRED_KEYS:
            errors.append(f"{where}: 未知顶层键「{key}」，模板只有 case_id/module/title/params 四键")
    params = data.get("params")
    if params is not None:
        if not isinstance(params, dict):
            errors.append(f"{where}: params 必须是键值映射")
        elif not params:
            errors.append(f"{where}: params 为空；提取不到配置项的用例不应生成配置文件")
        else:
            for key, value in params.items():
                if isinstance(value, str) and value.startswith("待定"):
                    short = value[:16] + ("…" if len(value) > 16 else "")
                    errors.append(
                        f"{where}: params 键「{key}」的值「{short}」以「待定」开头；"
                        "待定值写 null（toml 无 null 则省略该键），说明写进来源注释"
                    )
    if cases:
        case_id = data.get("case_id")
        if case_id is not None:
            case = cases.get(case_id)
            if case is None:
                errors.append(f"{where}: case_id「{case_id}」在提供的 case 文件里不存在")
            else:
                if data.get("title") != case["title"]:
                    errors.append(
                        f"{where}: title 与 case 文件不一致：配置「{data.get('title')}」，用例「{case['title']}」"
                    )
                if data.get("module") != case["module"]:
                    errors.append(
                        f"{where}: module 与 case 文件不一致：配置「{data.get('module')}」，用例「{case['module']}」"
                    )
    params_keys = set(params) if isinstance(params, dict) else set()
    for key in sorted(var_keys - params_keys):
        errors.append(
            f"{where}: 用例变量键「{key}」未进 params；case/steps 里的 <var.{key}> 占位符要能在 config 里取到值"
        )
    if global_file_keys is not None:
        for key in sorted(global_keys - global_file_keys):
            errors.append(f"{where}: 全局变量键「{key}」不在全局变量文件里")
        for key in sorted(global_keys & params_keys):
            errors.append(
                f"{where}: 全局变量键「{key}」已提供全局变量文件，不应再写进 params"
            )
    else:
        for key in sorted(global_keys - params_keys):
            errors.append(
                f"{where}: 未提供全局变量文件，全局变量键「{key}」须回填进 params"
            )
    if model_file_keys is not None:
        for key in sorted(model_keys - model_file_keys):
            errors.append(
                f"{where}: 型号变量键「{key}」不在型号变量列表里（model_var 的键要在列表中声明，真值在 profiles/<型号>.yaml）"
            )
    return errors


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="校验用例配置文件是否符合 templates/config-schema.md 的结构契约"
    )
    parser.add_argument("configs", nargs="+", help="待校验的配置文件，可多个")
    parser.add_argument(
        "--cases", nargs="*", default=[], help="来源 case 文件，用于对账 case_id/title/module"
    )
    parser.add_argument(
        "--steps",
        nargs="*",
        default=[],
        help="来源步骤文档，值占位符（var/global_var 键）从这里对账 params",
    )
    parser.add_argument(
        "--global-vars", default=None, help="全局变量 yaml 文件（global_var 类的值家）"
    )
    parser.add_argument(
        "--model-vars", default=None, help="型号变量列表 yaml 文件（model_var 键的声明，顶层平铺）"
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
            test_data = case["sections"].get("测试数据", {}).get("lines", [])
            ph_keys, bad_ph = collect_var_placeholders(test_data)
            # model_var 键收集后在提供型号变量列表时对账；值不进 config
            v_keys = ph_keys["var"]
            g_keys = ph_keys["global_var"]
            m_keys = ph_keys["model_var"]
            if bad_ph:
                report_bad_placeholders(path, bad_ph)
                return 1
            cases[case["id"]] = {
                "title": meta.get("用例标题"),
                "module": meta.get("所属模块"),
                "var_keys": v_keys,
                "global_keys": g_keys,
                "model_keys": m_keys,
            }

    steps_var_keys: dict = {}
    steps_global_keys: dict = {}
    steps_model_keys: dict = {}
    for name in args.steps:
        path = Path(name)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"读取失败：{path}: {exc}", file=sys.stderr)
            return 2
        doc, doc_errors = parse_steps_doc(text)
        if doc_errors:
            for err in doc_errors:
                print(f"FAIL {path}:{err}", file=sys.stderr)
            print(f"FAIL：steps 文档「{path}」结构有错，先修步骤文档", file=sys.stderr)
            return 1
        if doc is None:
            continue
        lines: list = []
        for section in doc["sections"].values():
            lines.extend(section["lines"])
        for sub in doc["substeps"].values():
            lines.extend(sub["lines"])
        ph_keys, bad_ph = collect_var_placeholders(lines)
        # model_var 键收集后在提供型号变量列表时对账；值不进 config
        v_keys = ph_keys["var"]
        g_keys = ph_keys["global_var"]
        m_keys = ph_keys["model_var"]
        if bad_ph:
            report_bad_placeholders(path, bad_ph)
            return 1
        steps_var_keys.setdefault(doc["id"], set()).update(v_keys)
        steps_global_keys.setdefault(doc["id"], set()).update(g_keys)
        steps_model_keys.setdefault(doc["id"], set()).update(m_keys)

    global_file_keys: set | None = None
    if args.global_vars:
        global_file_keys = read_flat_var_file(Path(args.global_vars), "全局变量文件")
        if global_file_keys is None:
            return 2
    model_file_keys: set | None = None
    if args.model_vars:
        model_file_keys = read_flat_var_file(Path(args.model_vars), "型号变量文件")
        if model_file_keys is None:
            return 2

    all_errors: list = []
    total = 0
    for name in args.configs:
        path = Path(name)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"读取失败：{path}: {exc}", file=sys.stderr)
            return 2
        data, err = parse_config(text, path.suffix)
        if err is not None:
            all_errors.append(f"{path}: {err}")
            continue
        if not isinstance(data, dict):
            all_errors.append(f"{path}: 顶层必须是键值映射")
            continue
        case_id = data.get("case_id")
        merged_var: set = set()
        merged_global: set = set()
        merged_model: set = set()
        if isinstance(case_id, str) and case_id in cases:
            merged_var |= cases[case_id]["var_keys"]
            merged_var |= steps_var_keys.get(case_id, set())
            merged_global |= cases[case_id]["global_keys"]
            merged_global |= steps_global_keys.get(case_id, set())
            merged_model |= cases[case_id]["model_keys"]
            merged_model |= steps_model_keys.get(case_id, set())
        all_errors.extend(
            validate_config(
                str(path), data, cases, merged_var, merged_global, global_file_keys,
                merged_model, model_file_keys,
            )
        )
        total += 1

    if all_errors:
        for err in all_errors:
            print(f"FAIL {err}", file=sys.stderr)
        print(f"FAIL：{len(all_errors)} 个问题，{total} 个配置文件", file=sys.stderr)
        return 1
    print(f"PASS：{total} 个配置文件符合模板")
    return 0


if __name__ == "__main__":
    sys.exit(main())