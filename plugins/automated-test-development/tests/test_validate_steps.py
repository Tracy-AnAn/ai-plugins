#!/usr/bin/env python3
"""validate_steps.py 的行为测试。

走 CLI 公共接口 `python3 validate_steps.py <步骤文档>… [--cases <case 文件>…]`，
断言退出码与报告。报告文本本身就是契约：错误消息带文档路径与章节或小节名。
"""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
VALIDATOR = PLUGIN_ROOT / "skills" / "steps" / "scripts" / "validate_steps.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
STEPS_DOCS = FIXTURES / "steps"


def run_validator(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class GoodDocsPass(unittest.TestCase):
    def test_cross_check_passes(self):
        proc = run_validator(
            str(STEPS_DOCS / "good-TC-LOGIN-002.md"),
            "--cases",
            str(FIXTURES / "good.md"),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PASS：1 份步骤文档", proc.stdout)

    def test_without_cases_sequential_only(self):
        proc = run_validator(str(STEPS_DOCS / "good-TC-LOGIN-002.md"))
        self.assertEqual(proc.returncode, 0, proc.stderr)


class BadDocsFail(unittest.TestCase):
    def test_each_violation_is_reported(self):
        proc = run_validator(
            str(STEPS_DOCS / "bad-TC-LOGIN-002.md"),
            "--cases",
            str(FIXTURES / "good.md"),
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = proc.stderr
        for fragment in (
            "缺少字段「来源」",
            "前置准备 1 没有命令块",
            "缺「**验证**」块",
            "必须以「通道：」开头",
            "不是环境入口名",
            "的键不在环境机器读块的 vars 里",
            "步骤小节与用例操作步骤不对应",
            "缺少章节「清理」",
            "未知章节「附加说明」",
        ):
            self.assertIn(fragment, report)
        # 九个问题：缺来源、前置无标注、缺验证块、断言缺通道、未知入口、
        # 环境占位符无 vars 键、步骤不对应、缺清理、未知章节
        fail_lines = [line for line in report.splitlines() if line.startswith("FAIL ")]
        self.assertEqual(len(fail_lines), 9, report)

    def test_missing_file_is_io_error(self):
        proc = run_validator(str(STEPS_DOCS / "no-such.md"))
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()