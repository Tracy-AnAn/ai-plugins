#!/usr/bin/env python3
"""validate_code.py 的行为测试。

走 CLI 公共接口 `python3 validate_code.py <robot 文件>… --vars <变量文件>…`，
断言退出码与报告。错误消息带文件路径、编号或变量名；不 dryrun 的环境
只测结构对账（robot 缺席时校验器明确提示，不算失败）。
"""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
VALIDATOR = PLUGIN_ROOT / "skills" / "coding" / "scripts" / "validate_code.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
CODE = FIXTURES / "code"


def run_validator(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def run_with_suite_vars(robot: Path) -> subprocess.CompletedProcess:
    """带两份变量文件（用例摊平 + 型号列表）跑结构对账。"""
    return run_validator(
        str(robot),
        "--vars",
        str(CODE / "vars-TC-NIC-001.yaml"),
        "--vars",
        str(FIXTURES / "configs" / "model-vars.yaml"),
    )


class StructuralAcceptance(unittest.TestCase):
    def test_good_suite_passes(self):
        proc = run_with_suite_vars(CODE / "good-TC-NIC-001.robot")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS：1 个 robot 文件通过结构对账", proc.stdout)

    def test_each_violation_is_reported(self):
        proc = run_with_suite_vars(CODE / "bad-TC-NIC-001.robot")
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = proc.stderr
        for fragment in (
            "恰一个测试",
            "缺优先级",
            "未在提供的变量文件里闭合",
            "引用的文件不存在",
        ):
            self.assertIn(fragment, report)
        # 四个违规：一文件两测试、tags 缺优先级、${nope_key} 未闭合、resource 不存在
        fail_lines = [line for line in report.splitlines() if line.startswith("FAIL ")]
        self.assertEqual(len(fail_lines), 4, report)


if __name__ == "__main__":
    unittest.main()
