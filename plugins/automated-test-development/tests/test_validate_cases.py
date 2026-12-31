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

MINIMAL_CASE = """# 测试用例：TC-LOGIN-001

- **用例标题**：登录页正常显示
- **所属模块**：登录
- **关联需求**：无
- **用例类型**：功能
- **优先级**：P3
- **执行方式**：自动化
- **前置条件**：无

## 测试环境

引用：{ref}

## 测试数据

无

## 操作步骤

1. 打开登录页

## 预期结果

1. 登录页正常显示

## 后置清理

无

## 备注

无
"""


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
        ):
            self.assertIn(fragment, report)
        # 七个问题：格式、缺字段、取值、条数、重复、未知章节、悬空引用
        fail_lines = [line for line in report.splitlines() if line.startswith("FAIL ")]
        self.assertEqual(len(fail_lines), 7, report)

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


class EnvMachineBlock(unittest.TestCase):
    """环境机器读块：无块合法，有块查结构，坏结构逐条报。"""

    def test_bad_block_structure_is_reported(self):
        proc = run_validator(str(FIXTURES / "bad-env-ref.md"))
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = proc.stderr
        for fragment in (
            "kind 为 web，必须有 url",
            "只有 cli 入口能带 session",
            "不在 web/api/cli/db 之内",
            "入口名「admin-api」重复",
            "有未知键「host」",
            "必须是引用",
            "不写明文",
            "必须带 via",
            "不在 interactive/exec 之内",
            "未知顶层键「vars」",
            "driver 必须是映射",
        ):
            self.assertIn(fragment, report)
        # 十个问题：web 缺 url、session 挂在非 cli、kind 取值、入口重名、
        # 未知键、auth 明文、cli 缺 via、session 取值、vars 待定字符串、driver 非映射
        fail_lines = [line for line in report.splitlines() if line.startswith("FAIL ")]
        self.assertEqual(len(fail_lines), 10, report)

    def test_env_without_block_passes(self):
        with tempfile.TemporaryDirectory() as td:
            env = Path(td) / "plain-env.md"
            env.write_text("# 纯人读环境\n\n- 只有拓扑描述\n", encoding="utf-8")
            case = Path(td) / "TC-LOGIN-001.md"
            case.write_text(MINIMAL_CASE.format(ref="plain-env.md"), encoding="utf-8")
            proc = run_validator(str(case))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("PASS：1 条用例", proc.stdout)


if __name__ == "__main__":
    unittest.main()