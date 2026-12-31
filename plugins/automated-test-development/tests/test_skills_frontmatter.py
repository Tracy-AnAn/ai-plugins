#!/usr/bin/env python3
"""行为测试：skills/ 下每个 skill 的 frontmatter 结构。

断言使用者能观察到的约定，不测实现细节：

- 每个 skill 目录有 SKILL.md
- frontmatter name 与目录名一致（斜杠命令的名字）
- 每个 skill 都设 disable-model-invocation: true，只支持显式调用
- 原则 skill 恰为 23 条，不含 kernel-source-evidence 与 explain-the-number
"""
import re
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"


def parse_frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    meta = {}
    for line in m.group(1).splitlines():
        mm = re.match(r"^([A-Za-z-]+):\s*(.*)$", line)
        if mm:
            val = mm.group(2).strip()
            if val.startswith('"') and val.endswith('"'):
                val = val[1:-1]
            meta[mm.group(1)] = val
    return meta


class SkillsFrontmatterTest(unittest.TestCase):
    def test_every_skill_dir_is_a_valid_explicit_skill(self):
        dirs = sorted(d for d in SKILLS.iterdir() if d.is_dir())
        self.assertTrue(dirs, "skills/ 为空")
        problems = []
        for d in dirs:
            skill = d / "SKILL.md"
            if not skill.is_file():
                problems.append(f"{d.name}: 缺 SKILL.md")
                continue
            meta = parse_frontmatter(skill.read_text(encoding="utf-8"))
            if meta.get("name") != d.name:
                problems.append(f"{d.name}: name={meta.get('name')!r} 与目录名不一致")
            if meta.get("disable-model-invocation") != "true":
                problems.append(f"{d.name}: 未设 disable-model-invocation: true")
            if not meta.get("description"):
                problems.append(f"{d.name}: 缺 description")
        self.assertEqual(problems, [], "\n".join(problems))

    def test_principle_selection_is_23(self):
        principles = sorted(
            d.name for d in SKILLS.iterdir() if d.is_dir() and d.name.startswith("principle-")
        )
        self.assertEqual(len(principles), 23, f"原则 skill 应为 23 条，实际 {len(principles)}")
        self.assertNotIn("principle-kernel-source-evidence", principles)
        self.assertNotIn("principle-explain-the-number", principles)


if __name__ == "__main__":
    unittest.main()