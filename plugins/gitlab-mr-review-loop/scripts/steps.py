#!/usr/bin/env python3
"""步骤选择与 effort 解析器。

把 --steps / --effort 参数解析为可执行的步骤列表和最终 effort。
effort 优先级：命令行 > 策略文件 > 默认值 max。
本模块不包含任何领域规则。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# 全部步骤，按执行顺序。每个对应一个独立 skill。
ALL_STEPS = [
    "policy",       # 读取策略，确定 effort 与步骤
    "constraints",  # 收集并验证调用者约束
    "context",      # MR → head_sha / diff 目标
    "review",       # 调用内置 /code-review
    "findings",     # 重跑证据、E2/E1/E0 分类、去重
    "publish",      # 组装并发布评论
    "fix",          # 修复与 L1 准出
    "push",         # 提交并 push
]

# 预设组合。用名字代替一长串步骤。
PRESETS = {
    "all": ALL_STEPS,
    "review": ["policy", "constraints", "context", "review", "findings"],
    "review-only": ["policy", "constraints", "context", "review", "findings"],
    "dry-run": ["policy", "constraints", "context", "review", "findings", "publish"],
    "fix": ["policy", "constraints", "context", "findings", "fix", "push"],
    "fix-only": ["policy", "constraints", "context", "findings", "fix", "push"],
}

VALID_EFFORTS = ("low", "medium", "high", "max")
DEFAULT_EFFORT = "max"

# 各步骤写出的产物，位于 .claude/mr-loop/run-<round>/。
ARTIFACTS = {
    "policy": "policy.json",
    "constraints": "constraints.json",
    "context": "context.json",
    "review": "review.json",
    "findings": "findings.json",
    "publish": "publish-preview.md",
    "fix": "fix.json",
    "push": "push.json",
}


class StepError(ValueError):
    pass


# 步骤依赖。选中某步时，自动补上它依赖的前置步骤。
# 依赖为空表示可独立运行；fix 需要 findings，publish 也需要 findings。
DEPENDENCIES = {
    "policy": [],
    "constraints": ["policy"],
    "context": ["policy"],
    "review": ["constraints", "context"],
    "findings": ["review"],
    "publish": ["findings"],
    "fix": ["findings"],
    "push": ["fix"],
}


def with_dependencies(chosen: list[str]) -> list[str]:
    """补齐依赖并闭包传递，按 ALL_STEPS 顺序返回。"""
    required = set(chosen)
    changed = True
    while changed:
        changed = False
        for step in list(required):
            for dep in DEPENDENCIES[step]:
                if dep not in required:
                    required.add(dep)
                    changed = True
    return [step for step in ALL_STEPS if step in required]


def parse_steps(spec: str | list[str] | None, no_deps: bool = False) -> list[str]:
    """解析 --steps：预设名、逗号分隔的步骤、或 all（默认）。

    默认自动补依赖。no_deps=True 时严格按输入执行，用于已有产物、只想重跑某步。
    """
    if spec is None or spec == "":
        return list(ALL_STEPS)
    tokens = spec if isinstance(spec, list) else [spec]
    chosen: list[str] = []
    for token in tokens:
        for part in str(token).split(","):
            part = part.strip()
            if not part:
                continue
            if part in PRESETS:
                for step in PRESETS[part]:
                    if step not in chosen:
                        chosen.append(step)
            elif part in ALL_STEPS:
                if part not in chosen:
                    chosen.append(part)
            else:
                raise StepError(
                    f"未知步骤或预设：{part}。可用步骤：{', '.join(ALL_STEPS)}。"
                    f"可用预设：{', '.join(PRESETS)}。"
                )
    ordered = [step for step in ALL_STEPS if step in chosen]
    return ordered if no_deps else with_dependencies(ordered)


def resolve_effort(cli_effort: str | None, policy_effort: str | None) -> tuple[str, str]:
    """返回 (最终 effort, 来源)。优先级：命令行 > 策略 > 默认。"""
    if cli_effort:
        effort = str(cli_effort).strip().lower()
        if effort not in VALID_EFFORTS:
            raise StepError(
                f"无效 effort：{cli_effort}。可用值：{', '.join(VALID_EFFORTS)}。"
            )
        return effort, "命令行"
    if policy_effort:
        effort = str(policy_effort).strip().lower()
        if effort not in VALID_EFFORTS:
            raise StepError(
                f"策略文件中的 effort 无效：{policy_effort}。可用值：{', '.join(VALID_EFFORTS)}。"
            )
        return effort, "策略文件"
    return DEFAULT_EFFORT, "默认值"


def load_policy_effort(path: Path | None) -> str | None:
    """从 policy.yaml 读 review.effort。没有 YAML 库时做最小解析。"""
    if not path or not path.exists():
        return None
    in_review = False
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        key = line.strip().split(":", 1)[0].strip()
        if indent == 0:
            in_review = key == "review"
            continue
        if in_review and key == "effort" and ":" in line:
            return line.split(":", 1)[1].strip().strip("'\"")
    return None


def build_plan(steps_spec, cli_effort, policy_path, no_deps=False) -> dict:
    """构造完整执行计划。"""
    steps = parse_steps(steps_spec, no_deps=no_deps)
    policy_effort = load_policy_effort(Path(policy_path) if policy_path else None)
    effort, source = resolve_effort(cli_effort, policy_effort)
    return {
        "steps": steps,
        "effort": effort,
        "effort_source": source,
        "artifacts": {step: ARTIFACTS[step] for step in steps},
        "artifact_dir": ".claude/mr-loop/run-<round>/",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="解析 MR 循环的步骤与 effort")
    parser.add_argument("--steps", default=None,
                        help="步骤或预设，逗号分隔。默认 all。预设：all/review/dry-run/fix")
    parser.add_argument("--effort", default=None,
                        help="审查强度：low/medium/high/max。覆盖策略文件。")
    parser.add_argument("--policy", default=None, help="policy.yaml 路径")
    parser.add_argument("--no-deps", action="store_true",
                        help="严格按输入执行，不补依赖。用于已有产物时只重跑某步。")
    args = parser.parse_args(argv)

    try:
        plan = build_plan(args.steps, args.effort, args.policy, args.no_deps)
    except StepError as exc:
        print(f"参数错误：{exc}", file=sys.stderr)
        return 2

    print(json.dumps(plan, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
