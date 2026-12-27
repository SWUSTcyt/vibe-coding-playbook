"""验证需求入口能携带可选指南，不依赖或覆盖本机专项技能。"""
import contextlib
import io
from pathlib import Path
import runpy
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SYNC = runpy.run_path(str(ROOT / "scripts/sync-skills.py"))
GUIDE = Path("reference/product-decision-guide.md")
OPTIONAL = ("test-product-idea", "enterprise-discovery", "check-metric")


class ProductDecisionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT / "tests")
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name)
        self.guide = self.project / GUIDE
        self.rules = self.project / "AGENTS.md"
        self.rules.write_bytes(b"keep project rules")

    def sync(self, action, expected=0):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = SYNC[action](self.project)
        self.assertEqual(status, expected, output.getvalue())
        self.assertEqual(self.rules.read_bytes(), b"keep project rules")
        return output.getvalue()

    def test_clean_install_without_optional_skills(self):
        self.sync("install_project")
        self.sync("check_install")
        self.assertTrue(self.guide.is_file())
        self.assertEqual(self.guide.read_bytes(), (ROOT / GUIDE).read_bytes())
        for client in (".cursor", ".claude"):
            skills = self.project / client / "skills"
            self.assertIn(GUIDE.name, SYNC["referenced_references"]([skills / "plan-spec"]))
            for name in OPTIONAL:
                self.assertFalse((skills / name).exists())

    def test_missing_and_outdated_guide(self):
        self.sync("install_project")
        self.assertTrue(self.guide.is_file())
        self.guide.rename(self.guide.with_suffix(".old"))
        self.assertIn(GUIDE.name, self.sync("check_install", 1))
        self.guide.write_bytes(b"stale")
        self.assertIn(GUIDE.name, self.sync("check_install", 1))
        self.assertEqual(self.guide.read_bytes(), b"stale")
        self.sync("install_project")
        self.sync("check_install")

    def test_preserve_project_skills(self):
        # 项目自带的技能仍按现有策略报“多余”，不可被安装或校验覆盖。
        existing = []
        for name in OPTIONAL:
            entry = self.project / ".cursor/skills" / name / "SKILL.md"
            entry.parent.mkdir(parents=True)
            entry.write_bytes(b"project version")
            existing.append(entry)
        self.sync("install_project")
        result = self.sync("check_install", 1)
        for entry in existing:
            self.assertIn(entry.parent.name, result)
            self.assertEqual(entry.read_bytes(), b"project version")


if __name__ == "__main__":
    unittest.main()
