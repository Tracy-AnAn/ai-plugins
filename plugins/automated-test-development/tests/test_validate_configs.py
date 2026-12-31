#!/usr/bin/env python3
"""validate_configs.py 的行为测试。

走 CLI 公共接口 `python3 validate_configs.py <配置文件>… [--cases <case 文件>…]`，
断言退出码与报告。报告文本本身就是契约：错误消息带配置路径与键名。
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
VALIDATOR = PLUGIN_ROOT / "skills" / "config" / "scripts" / "validate_configs.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
CONFIGS = FIXTURES / "configs"
STEPS = FIXTURES / "steps"


def run_validator(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class GoodConfigsPass(unittest.TestCase):
    def test_three_formats_pass_cross_check(self):
        proc = run_validator(
            str(CONFIGS / "TC-LOGIN-001.json"),
            str(CONFIGS / "TC-LOGIN-002.yaml"),
            str(CONFIGS / "TC-LOGIN-001.toml"),
            "--steps",
            str(STEPS / "good-TC-LOGIN-002.md"),
            "--cases",
            str(FIXTURES / "good.md"),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PASS：3 个配置文件", proc.stdout)

    def test_without_cases_schema_only(self):
        proc = run_validator(str(CONFIGS / "TC-LOGIN-002.yaml"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PASS：1 个配置文件", proc.stdout)


class BadConfigsFail(unittest.TestCase):
    def test_each_violation_is_reported(self):
        proc = run_validator(
            str(CONFIGS / "bad-missing-params.yaml"),
            str(CONFIGS / "bad-mismatch.yaml"),
            str(CONFIGS / "bad-title.yaml"),
            str(CONFIGS / "bad-unsupported.ini"),
            str(CONFIGS / "bad-syntax.yaml"),
            str(CONFIGS / "bad-syntax.json"),
            str(CONFIGS / "bad-pending.yaml"),
            "--cases",
            str(FIXTURES / "good.md"),
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = proc.stderr
        for fragment in (
            "缺少必填键「params」",
            "在提供的 case 文件里不存在",
            "title 与 case 文件不一致",
            "不支持的配置格式",
            "解析失败",
            "以「待定」开头",
        ):
            self.assertIn(fragment, report)
        # 七个问题：缺键、case_id 不存在、title 不一致、格式不支持、yaml 语法、json 语法、待定字符串占位
        fail_lines = [line for line in report.splitlines() if line.startswith("FAIL ")]
        self.assertEqual(len(fail_lines), 7, report)

    def test_missing_file_is_io_error(self):
        proc = run_validator(str(CONFIGS / "no-such.yaml"))
        self.assertEqual(proc.returncode, 2)


class GlobalVarResolution(unittest.TestCase):
    """值占位符对账：var 键进 params；global_var 键进全局文件，未提供则回填 params。"""

    def test_missing_global_fallback_is_reported(self):
        proc = run_validator(
            str(CONFIGS / "bad-missing-global.yaml"),
            "--steps",
            str(STEPS / "good-TC-LOGIN-002.md"),
            "--cases",
            str(FIXTURES / "good.md"),
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = proc.stderr
        self.assertIn("须回填进 params", report)
        fail_lines = [line for line in report.splitlines() if line.startswith("FAIL ")]
        self.assertEqual(len(fail_lines), 1, report)

    def test_global_file_provides_values(self):
        proc = run_validator(
            str(CONFIGS / "bad-missing-global.yaml"),
            "--steps",
            str(STEPS / "good-TC-LOGIN-002.md"),
            "--cases",
            str(FIXTURES / "good.md"),
            "--global-vars",
            str(CONFIGS / "global-vars.yaml"),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PASS：1 个配置文件", proc.stdout)

    def test_duplicate_global_in_params_is_reported(self):
        proc = run_validator(
            str(CONFIGS / "TC-LOGIN-002.yaml"),
            "--steps",
            str(STEPS / "good-TC-LOGIN-002.md"),
            "--cases",
            str(FIXTURES / "good.md"),
            "--global-vars",
            str(CONFIGS / "global-vars.yaml"),
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = proc.stderr
        self.assertIn("不应再写进 params", report)
        fail_lines = [line for line in report.splitlines() if line.startswith("FAIL ")]
        self.assertEqual(len(fail_lines), 1, report)


class GlobalListShape(unittest.TestCase):
    """--global-vars 收顶层平铺的变量列表；params 壳（robot 取不到值）报用法错误。"""

    def test_params_shell_is_rejected(self):
        proc = run_validator(
            str(CONFIGS / "TC-LOGIN-002.yaml"),
            "--cases",
            str(FIXTURES / "good.md"),
            "--global-vars",
            str(CONFIGS / "bad-global-shell.yaml"),
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("顶层平铺", proc.stderr)


class ModelVarClosure(unittest.TestCase):
    """--model-vars 收型号变量列表：model_var 键要在列表里声明，真值在 profiles/<型号>.yaml。"""

    def test_model_var_keys_closed_pass(self):
        proc = run_validator(
            str(CONFIGS / "TC-NIC-001.yaml"),
            "--steps",
            str(STEPS / "good-TC-NIC-001.md"),
            "--cases",
            str(FIXTURES / "good-nic.md"),
            "--model-vars",
            str(CONFIGS / "model-vars.yaml"),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PASS：1 个配置文件", proc.stdout)

    def test_model_var_key_missing_is_reported(self):
        proc = run_validator(
            str(CONFIGS / "TC-NIC-001.yaml"),
            "--steps",
            str(STEPS / "good-TC-NIC-001.md"),
            "--cases",
            str(FIXTURES / "good-nic.md"),
            "--model-vars",
            str(CONFIGS / "bad-model-vars.yaml"),
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = proc.stderr
        self.assertIn("不在型号变量列表里", report)
        fail_lines = [line for line in report.splitlines() if line.startswith("FAIL ")]
        self.assertEqual(len(fail_lines), 1, report)


class ModelVarIgnored(unittest.TestCase):
    """model_var 键的值家在被测型号的变量列表，config 不对账、不要求进 params。"""

    def test_model_var_keys_not_required_in_params(self):
        proc = run_validator(
            str(CONFIGS / "TC-NIC-001.yaml"),
            "--steps",
            str(STEPS / "good-TC-NIC-001.md"),
            "--cases",
            str(FIXTURES / "good-nic.md"),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PASS：1 个配置文件", proc.stdout)


MINIMAL_CASE_BAD_PH = """# 测试用例：TC-LOGIN-001

- **用例标题**：登录页正常显示
- **所属模块**：登录
- **关联需求**：无
- **用例类型**：功能
- **优先级**：P3
- **执行方式**：自动化
- **前置条件**：无

## 测试环境

无

## 测试数据

超 MTU 丢包计数名 <model_var.Bad-Key>

## 操作步骤

1. 打开登录页

## 预期结果

1. 登录页正常显示

## 后置清理

无

## 备注

无
"""


class BadPlaceholders(unittest.TestCase):
    """case/steps 里的非法占位符在进对账前拦截，共用一份报错消息。"""

    def test_bad_placeholder_in_case_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            case = Path(td) / "TC-LOGIN-001.md"
            case.write_text(MINIMAL_CASE_BAD_PH, encoding="utf-8")
            proc = run_validator(
                str(CONFIGS / "TC-LOGIN-002.yaml"),
                "--cases",
                str(case),
            )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = proc.stderr
        self.assertIn("非法占位符「<model_var.Bad-Key>」", report)
        self.assertIn("型号变量写 <model_var.键>", report)
        fail_lines = [line for line in report.splitlines() if line.startswith("FAIL ")]
        self.assertEqual(len(fail_lines), 1, report)


if __name__ == "__main__":
    unittest.main()