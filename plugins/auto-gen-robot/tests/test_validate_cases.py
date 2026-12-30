#!/usr/bin/env python3
"""validate_cases.py 的行为测试。

走 CLI 公共接口 `python3 validate_cases.py <文件>…`，断言退出码与报告。
报告文本本身就是契约：错误消息带用例编号与字段名，改动消息即改动行为。
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
VALIDATOR = (
    PLUGIN_ROOT / "skills" / "testcase" / "scripts" / "validate_cases.py"
)
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def run_validator(*files: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), *files],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class GoodFilePasses(unittest.TestCase):
    def test_zero_errors_and_case_count(self):
        proc = run_validator(str(FIXTURES / "good.md"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PASS：2 条用例", proc.stdout)


class BadFileFails(unittest.TestCase):
    def test_each_violation_is_reported(self):
        proc = run_validator(str(FIXTURES / "bad.md"))
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = proc.stderr
        for fragment in (
            "编号格式错误",
            "缺少字段「前置条件」",
            "P5",
            "P0/P1/P2/P3",
            "条数不一致",
            "编号重复",
            "未知章节「实际结果」",
            "测试环境引用的文件不存在",
            "测试框架必须是 Robot Framework 或 pytest",
        ):
            self.assertIn(fragment, report)
        # 八个问题：格式、缺字段、取值、框架、条数、重复、未知章节、悬空引用
        fail_lines = [line for line in report.splitlines() if line.startswith("FAIL ")]
        self.assertEqual(len(fail_lines), 8, report)

    def test_duplicate_across_files(self):
        good = str(FIXTURES / "good.md")
        proc = run_validator(good, good)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("编号重复", proc.stderr)

    def test_missing_file_is_io_error(self):
        proc = run_validator(str(FIXTURES / "no-such.md"))
        self.assertEqual(proc.returncode, 2)

    def test_file_without_cases(self):
        with tempfile.TemporaryDirectory() as td:
            empty = Path(td) / "plain.md"
            empty.write_text("这里没有任何用例\n", encoding="utf-8")
            proc = run_validator(str(empty))
            self.assertEqual(proc.returncode, 1)
            self.assertIn("没有用例", proc.stderr)


if __name__ == "__main__":
    unittest.main()