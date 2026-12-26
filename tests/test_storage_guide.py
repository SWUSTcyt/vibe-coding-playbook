"""真实安装到临时项目，确认指南随开发与测试入口交付。"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
GUIDE = Path("reference/storage-guide.md")


class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT / "tests")
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name)
        self.instructions = self.project / "AGENTS.md"
        self.instructions.write_bytes(b"keep local rules")
        self.sync()

    def sync(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(ROOT / "scripts/sync-skills.py"),
             "--install", str(self.project), *args],
            capture_output=True, encoding="utf-8", timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        if not success:
            self.assertIn(GUIDE.name, result.stdout)
        self.assertEqual(self.instructions.read_bytes(), b"keep local rules")

    def test_install(self):
        self.sync("--check")
        self.assertTrue((self.project / GUIDE).is_file())
        self.assertEqual((self.project / GUIDE).read_bytes(), (ROOT / GUIDE).read_bytes())
        for target in (".cursor", ".claude"):
            skills = self.project / target / "skills"
            self.assertFalse((skills / "storage-guard").exists())
            for name in ("execute-implement", "verify-test"):
                instruction = (skills / name / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn(GUIDE.as_posix(), instruction)

    def test_drift_and_repair(self):
        guide = self.project / GUIDE
        guide.rename(guide.with_suffix(".old"))
        self.sync("--check", success=False)
        guide.write_bytes(b"old version")
        self.sync("--check", success=False)
        self.assertEqual(guide.read_bytes(), b"old version")
        self.sync()
        self.sync("--check")
        self.assertEqual(guide.read_bytes(), (ROOT / GUIDE).read_bytes())


if __name__ == "__main__":
    unittest.main()
