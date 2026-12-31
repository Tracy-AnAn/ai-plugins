#!/usr/bin/env python3
"""coding skill 的输入闸：五件套在位检查加三段产物校验器串联。

逐用例查五件套在位：case 文件、steps/<编号>.md、configs/<编号>.<扩展名>
（yaml/yml/json/toml 依序找），加套件级全局变量列表与型号变量列表。位置
默认按 case 文件所在目录推定（目录参数即目录本身），--steps-dir/
--configs-dir/--global-vars/--model-vars 可改。缺件逐条报告；齐备后依次
串跑 validate_cases、validate_steps、validate_configs（占位符对账与
--global-vars/--model-vars 的列表闭合），任一非零即拦，不进生成。
只读、只报告，不修改任何文件。
退出码：0 全部通过，1 缺件或校验未通过，2 用法或读取失败。
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # 跨目录导入不在插件里留 __pycache__
PLUGIN_ROOT = Path(__file__).resolve().parents[3]
SKILLS = PLUGIN_ROOT / "skills"
sys.path.insert(0, str(SKILLS / "testcase" / "scripts"))
from validate_cases import parse_cases  # noqa: E402

CONFIG_EXTS = ("yaml", "yml", "json", "toml")
STAGES = {
    "validate_cases": SKILLS / "testcase" / "scripts" / "validate_cases.py",
    "validate_steps": SKILLS / "steps" / "scripts" / "validate_steps.py",
    "validate_configs": SKILLS / "config" / "scripts" / "validate_configs.py",
}


def expand_case_args(names: list) -> tuple[list, int]:
    """把位置参数摊成 case 文件列表：目录取顶层 *.md（不递归、排序），文件直通。"""
    files: list = []
    for name in names:
        path = Path(name)
        if path.is_dir():
            files.extend(sorted(path.glob("*.md")))
        elif path.is_file():
            files.append(path)
        else:
            print(f"读取失败：{name}：不是文件也不是目录", file=sys.stderr)
            return [], 2
    seen: set = set()
    unique: list = []
    for path in files:
        if path not in seen:
            seen.add(path)
            unique.append(path)
    if not unique:
        print(f"FAIL 没有找到用例文件：{'、'.join(names)}", file=sys.stderr)
        return [], 1
    return unique, 0


def find_config(configs_dir: Path, case_id: str) -> Path | None:
    """按 yaml/yml/json/toml 依序找用例配置文件。"""
    for ext in CONFIG_EXTS:
        candidate = configs_dir / f"{case_id}.{ext}"
        if candidate.is_file():
            return candidate
    return None


def run_stage(stage: str, cmd: list) -> int:
    """跑一个校验器并转发其输出。返回退出码；非零时点名单。"""
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if proc.stdout:
        print(proc.stdout, end="")
    if proc.stderr:
        print(proc.stderr, end="", file=sys.stderr)
    if proc.returncode != 0:
        print(f"输入闸：{stage} 未通过", file=sys.stderr)
    return proc.returncode


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="coding 输入闸：五件套在位检查并串 validate_cases/steps/configs"
    )
    parser.add_argument("cases", nargs="+", help="case 文件或目录，可多个；目录摊成顶层 *.md")
    parser.add_argument(
        "--steps-dir", default=None, help="步骤文档目录（默认 <case 所在目录>/steps）"
    )
    parser.add_argument(
        "--configs-dir", default=None, help="配置文件目录（默认 <case 所在目录>/configs）"
    )
    parser.add_argument(
        "--global-vars", default=None, help="全局变量列表 yaml（默认 <case 所在目录>/global-vars.yaml）"
    )
    parser.add_argument(
        "--model-vars", default=None, help="型号变量列表 yaml（默认 <case 所在目录>/model-vars.yaml）"
    )
    args = parser.parse_args(argv)

    case_files, rc = expand_case_args(args.cases)
    if rc:
        return rc

    missing: list = []
    bundles_by_root: dict[Path, dict] = {}
    total = 0
    for path in case_files:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"读取失败：{path}: {exc}", file=sys.stderr)
            return 2
        root = path.parent
        bundle = bundles_by_root.setdefault(
            root,
            {
                "cases": [],
                "steps": [],
                "configs": [],
                "global_vars": Path(args.global_vars)
                if args.global_vars
                else root / "global-vars.yaml",
                "model_vars": Path(args.model_vars)
                if args.model_vars
                else root / "model-vars.yaml",
            },
        )
        bundle["cases"].append(path)
        steps_dir = Path(args.steps_dir) if args.steps_dir else root / "steps"
        configs_dir = Path(args.configs_dir) if args.configs_dir else root / "configs"
        parsed, _ = parse_cases(text)
        total += len(parsed)
        for case in parsed:
            case_id = case["id"]
            steps_path = steps_dir / f"{case_id}.md"
            if steps_path.is_file():
                bundle["steps"].append(steps_path)
            else:
                missing.append(f"用例 {case_id} 缺步骤文档：{steps_path}")
            config_path = find_config(configs_dir, case_id)
            if config_path is not None:
                bundle["configs"].append(config_path)
            else:
                missing.append(
                    f"用例 {case_id} 缺配置文件：{configs_dir}/{case_id}.{{yaml,yml,json,toml}}"
                )

    for bundle in bundles_by_root.values():
        for key, label in (("global_vars", "全局"), ("model_vars", "型号")):
            if not bundle[key].is_file():
                missing.append(f"缺{label}变量列表：{bundle[key]}")

    if missing:
        for item in missing:
            print(f"FAIL {item}", file=sys.stderr)
        print(f"FAIL：{len(missing)} 个缺口，先补齐五件套再进生成", file=sys.stderr)
        return 1

    cmd_cases = [sys.executable, str(STAGES["validate_cases"]), *(str(p) for p in case_files)]
    if run_stage("validate_cases", cmd_cases):
        return 1
    steps_all = [p for bundle in bundles_by_root.values() for p in bundle["steps"]]
    cmd_steps = [
        sys.executable,
        str(STAGES["validate_steps"]),
        *(str(p) for p in steps_all),
        "--cases",
        *(str(p) for p in case_files),
    ]
    if run_stage("validate_steps", cmd_steps):
        return 1
    for bundle in bundles_by_root.values():
        cmd_config = [
            sys.executable,
            str(STAGES["validate_configs"]),
            *(str(p) for p in bundle["configs"]),
            "--cases",
            *(str(p) for p in bundle["cases"]),
            "--steps",
            *(str(p) for p in bundle["steps"]),
            "--global-vars",
            str(bundle["global_vars"]),
            "--model-vars",
            str(bundle["model_vars"]),
        ]
        if run_stage("validate_configs", cmd_config):
            return 1

    print(f"PASS：{total} 条用例五件套齐备且闭合")
    return 0


if __name__ == "__main__":
    sys.exit(main())
