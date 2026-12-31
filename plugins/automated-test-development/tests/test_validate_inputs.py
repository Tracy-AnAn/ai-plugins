#!/usr/bin/env python3
"""validate_inputs.py 的行为测试。

走 CLI 公共接口 `python3 validate_inputs.py <case 文件或目录>…`，在临时
目录里拼出五件套再断言退出码与报告。缺口消息本身是契约：带用例编号
与期望路径。目录参数摊成顶层 *.md。
"""
from __future__ import annotations

import contextlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
VALIDATOR = PLUGIN_ROOT / "skills" / "coding" / "scripts" / "validate_inputs.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

# 五件套：相对临时根的落点 → 来源 fixture。steps 按闸的默认落点
# <用例编号>.md 放，fixture 文件名里的 good- 前缀不进落点。
PIECES = {
    "good-nic.md": FIXTURES / "good-nic.md",
    "steps/TC-NIC-001.md": FIXTURES / "steps" / "good-TC-NIC-001.md",
    "configs/TC-NIC-001.yaml": FIXTURES / "configs" / "TC-NIC-001.yaml",
    "global-vars.yaml": FIXTURES / "configs" / "global-vars.yaml",
    "model-vars.yaml": FIXTURES / "configs" / "model-vars.yaml",
}


def run_validator(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


@contextlib.contextmanager
def make_root(omit=()):
    """拼一棵五件套齐备的临时树；omit 里的件不放，制造缺口。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for rel, src in PIECES.items():
            if rel in omit:
                continue
            dst = root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dst)
        yield root


class FivePiecesGate(unittest.TestCase):
    def test_five_pieces_pass(self):
        with make_root() as root:
            proc = run_validator(str(root / "good-nic.md"))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS：1 条用例五件套齐备且闭合", proc.stdout)

    def test_directory_arg_discovers_cases(self):
        with make_root() as root:
            proc = run_validator(str(root))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS：1 条用例五件套齐备且闭合", proc.stdout)

    def test_missing_steps_is_reported(self):
        with make_root(omit=("steps/TC-NIC-001.md",)) as root:
            proc = run_validator(str(root / "good-nic.md"))
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("缺步骤文档", proc.stderr)
        self.assertIn("TC-NIC-001", proc.stderr)

    def test_missing_model_list_is_reported(self):
        with make_root(omit=("model-vars.yaml",)) as root:
            proc = run_validator(str(root / "good-nic.md"))
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("缺型号变量列表", proc.stderr)
        self.assertIn(f"{root / 'model-vars.yaml'}", proc.stderr)


if __name__ == "__main__":
    unittest.main()
