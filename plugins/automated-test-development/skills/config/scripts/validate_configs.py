#!/usr/bin/env python3
"""校验用例配置文件是否符合 templates/config-schema.md 的结构契约。

逐个配置文件检查：类型在支持范围内（json/yaml/toml）、文件可解析、
四个必填键齐全（case_id/module/title/params）、params 是非空映射、
没有多余顶层键、待定值写 null（「待定」字符串占位报错）。
给了 case 文件时加对账：case_id 存在，title 与
module 和 case 文件一致。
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
from validate_cases import parse_cases  # noqa: E402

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


def validate_config(label: str, data: dict, cases: dict) -> list:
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
    return errors


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="校验用例配置文件是否符合 templates/config-schema.md 的结构契约"
    )
    parser.add_argument("configs", nargs="+", help="待校验的配置文件，可多个")
    parser.add_argument(
        "--cases", nargs="*", default=[], help="来源 case 文件，用于对账 case_id/title/module"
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
            cases[case["id"]] = {"title": meta.get("用例标题"), "module": meta.get("所属模块")}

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
        all_errors.extend(validate_config(str(path), data, cases))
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