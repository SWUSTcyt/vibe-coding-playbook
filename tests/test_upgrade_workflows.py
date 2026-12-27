"""用真实旧版和隔离的临时项目验证批量升级的写入边界。"""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILLS = Path(".claude/skills")
SPEC = SKILLS / "plan-spec/SKILL.md"
GUIDE = Path("reference/storage-guide.md")
SOURCE = ROOT / "skills/plan-spec/SKILL.md"
spec = importlib.util.spec_from_file_location("upgrade_workflows", ROOT / "scripts/upgrade_workflows.py")
upgrade = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = upgrade
spec.loader.exec_module(upgrade)


def snapshot(project):
    """同时检查内容和修改时间，避免重复执行时无谓重写。"""
    return {p.relative_to(project): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in project.rglob("*") if p.is_file()}


class UpgradeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = subprocess.run(
            ["git", "show", "e6ed8fa:skills/plan-spec/SKILL.md"], cwd=ROOT,
            capture_output=True, check=True, timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        ).stdout

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT / "tests")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "projects"
        runs = patch.object(upgrade, "RUNS", Path(tmp.name) / "runs")
        runs.start()
        self.addCleanup(runs.stop)

    def project(self, name):
        project = self.root / name
        shutil.copytree(ROOT / "skills", project / SKILLS)
        (project / SPEC).write_bytes(self.old)
        (project / "AGENTS.md").write_bytes(b"local rules")
        (project / SKILLS / "plan-spec/local.md").write_bytes(b"extra file")
        extra = project / SKILLS / "local/SKILL.md"
        extra.parent.mkdir()
        extra.write_bytes(b"extra skill")
        return project

    def test_preview_upgrade_and_repeat(self):
        project = self.project("普通 项目")
        args = ["--project", str(project)]
        original = snapshot(project)
        self.assertNotEqual(self.old, SOURCE.read_bytes())
        upgrade.main(args)
        self.assertEqual(snapshot(project), original)
        self.assertEqual(upgrade.main([*args, "--apply"]), 0)
        self.assertEqual((project / SPEC).read_bytes(), SOURCE.read_bytes())
        self.assertEqual((project / GUIDE).read_bytes(), (ROOT / GUIDE).read_bytes())
        updated = snapshot(project)
        for path in ("AGENTS.md", SKILLS / "plan-spec/local.md", SKILLS / "local/SKILL.md"):
            self.assertEqual(updated[Path(path)], original[Path(path)])
        self.assertEqual(upgrade.main([*args, "--apply"]), 0)
        self.assertEqual(snapshot(project), updated)

    def test_custom_file_blocks_only_its_project(self):
        custom = self.project("custom")
        (custom / GUIDE).parent.mkdir()
        (custom / GUIDE).write_bytes(b"locally edited")
        original = snapshot(custom)
        safe = self.project("safe")
        result = upgrade.main(["--project", str(custom), "--project", str(safe), "--apply"])
        self.assertNotEqual(result, 0)
        self.assertEqual(snapshot(custom), original)
        self.assertEqual((safe / SPEC).read_bytes(), SOURCE.read_bytes())

    def test_custom_skill_blocks_project(self):
        custom = self.project("custom")
        (custom / SPEC).write_bytes(self.old + b"\nlocal instructions\n")
        original = snapshot(custom)
        self.assertNotEqual(upgrade.main(["--project", str(custom), "--apply"]), 0)
        self.assertEqual(snapshot(custom), original)

    def test_partial_install_is_untouched(self):
        partial = self.root / "partial"
        (partial / SPEC).parent.mkdir(parents=True)
        (partial / SPEC).write_bytes(self.old)
        original = snapshot(partial)
        self.assertNotEqual(upgrade.main(["--project", str(partial), "--apply"]), 0)
        self.assertEqual(snapshot(partial), original)

    def test_linked_reference_is_untouched(self):
        project = self.project("linked")
        outside = self.root.parent / "outside"
        outside.mkdir()
        link = project / "reference"
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(outside), str(link))
        else:
            link.symlink_to(outside, target_is_directory=True)
        original = snapshot(project)
        self.assertNotEqual(upgrade.main(["--project", str(project), "--apply"]), 0)
        self.assertEqual(snapshot(project), original)
        self.assertEqual(list(outside.iterdir()), [])

    def test_discovery_boundaries(self):
        (self.root / "repo/.git").mkdir(parents=True)
        self.assertEqual(upgrade.main(["--root", str(self.root), "--apply"]), 0)
        self.assertEqual(list((self.root / "repo").iterdir()), [self.root / "repo/.git"])
        included = self.project("a/b/c/d")
        excluded = [self.project(name) for name in (
            "repo/internal", ".hidden/app", "node_modules/app", "a/b/c/e/f", "parent/nested",
        )]
        parent = self.project("parent")
        originals = [snapshot(p) for p in excluded]
        self.assertEqual(upgrade.main(["--root", str(self.root), "--apply"]), 0)
        for project in (included, parent):
            self.assertEqual((project / SPEC).read_bytes(), SOURCE.read_bytes())
        self.assertEqual([snapshot(p) for p in excluded], originals)


    def test_rollback_after_late_failure_and_backup(self):
        project = self.project("recover")
        state = snapshot(project)
        seen = []
        original = upgrade.replace

        def fail_once(path, before, after):
            seen.append(path)
            if len(seen) == 5:
                raise OSError("模拟写盘失败")
            return original(path, before, after)

        with patch.object(upgrade, "replace", side_effect=fail_once):
            self.assertEqual(upgrade.main(["--project", str(project), "--apply"]), 1)
        self.assertGreater(len(seen), 5)
        self.assertEqual({k:v[0] for k,v in state.items()}, {k:v[0] for k,v in snapshot(project).items()})
        manifest, = upgrade.RUNS.glob("*/*/manifest.json")
        self.assertEqual((manifest.parent / "before" / SPEC).read_bytes(), self.old)
        self.assertIsNone(json.loads(manifest.read_text(encoding="utf8"))["changes"][GUIDE.as_posix()]["before"])

    def test_do_not_undo_later_user_edits(self):
        project = self.project("concurrent")
        path = project / SPEC
        data = {str(SPEC): b"replace me", "new.txt": b"next"}
        before = {str(SPEC): self.old, "new.txt": None}
        original = upgrade.replace

        def interrupt(target, old, new):
            if target == project / "new.txt":
                path.write_bytes(b"edited while upgrading")
                raise OSError("模拟同时编辑")
            return original(target, old, new)

        with patch.object(upgrade, "replace", side_effect=interrupt):
            with self.assertRaisesRegex(ValueError, "人工恢复"):
                upgrade.install(project, data, before, project.parent/"backup", "fixture")
        self.assertEqual(path.read_bytes(), b"edited while upgrading")

    def test_whole_skill_link(self):
        project = self.root / "shared"
        path = project / ".agents/skills/vibe-coding"
        path.parent.mkdir(parents=True)
        src = ROOT / "skills"
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(src), str(path))
        else:
            path.symlink_to(src, target_is_directory=True)
        self.assertEqual(upgrade.main(["--project", str(project), "--apply"]), 0)
        self.assertEqual(path.resolve(), src)
        self.assertFalse((project / "templates").exists())
        self.assertFalse(upgrade.RUNS.exists())

    def test_do_not_follow_file_hardlink(self):
        project = self.project("link")
        other = self.root / "external"
        os.link(project / SPEC, other)
        self.assertEqual(upgrade.main(["--project", str(project), "--apply"]), 1)
        self.assertEqual(other.read_bytes(), self.old)
        self.assertFalse(upgrade.RUNS.exists())

    def test_worktree_boundary(self):
        project = self.project("tree")
        (project/".git").write_text("gitdir: elsewhere")
        state = snapshot(project)
        self.assertEqual(upgrade.main(["--project", str(project), "--apply"]), 1)
        self.assertEqual(upgrade.main(["--root", str(self.root), "--apply"]), 0)
        self.assertEqual(snapshot(project), state)

    def test_source_alias_and_duplicate_project(self):
        project = self.project("target")
        self.assertEqual(upgrade.main(["--project", str(ROOT / "tests/..")]), 1)
        self.assertEqual(upgrade.main(["--project", str(project), "--project", str(project / ".claude/.."), "--apply"]), 0)
        self.assertEqual(len(list(upgrade.RUNS.glob("*/*/manifest.json"))), 1)

    def test_other_playbook_checkout_is_not_an_installation(self):
        project = self.project("another-checkout")
        shutil.copytree(ROOT / "skills", project / "skills")
        (project / "scripts").mkdir()
        (project / "scripts/sync-skills.py").write_text("raise RuntimeError()")
        state = snapshot(project)
        self.assertEqual(upgrade.main(["--root", str(self.root), "--apply"]), 1)
        self.assertEqual(snapshot(project), state)

    def test_temp_cleanup_cannot_strand_a_published_file(self):
        self.root.mkdir()
        path = self.root / "new"
        unlink = Path.unlink
        denied = []

        def fail_once(p, *args, **kwargs):
            if p != path and not denied:
                denied.append(p)
                raise PermissionError("模拟暂存清理失败")
            unlink(p, *args, **kwargs)

        with patch.object(Path, "unlink", fail_once):
            if os.name == "nt":
                upgrade.replace(path, None, b"new")
                self.assertEqual(path.read_bytes(), b"new")
                self.assertEqual(list(self.root.iterdir()), [path])
                self.assertFalse(denied)
            else:
                with self.assertRaises(PermissionError):
                    upgrade.replace(path, None, b"new")
                self.assertEqual(list(self.root.iterdir()), [])

    def test_fast_forward_and_guardrails(self):
        # 仅在临时目录创建两个空白测试库，模拟本地远端和一键入口，不访问网络。
        self.root.mkdir()
        origin = self.root / "upstream"
        checkout = self.root / "local"

        def git(cwd, *args):
            subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                            "-c", "commit.gpgsign=false", *args], cwd=cwd, capture_output=True,
                           timeout=15, check=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0)
        git(self.root, "init", "-b", "master", str(origin))
        script = origin / "scripts/upgrade_workflows.py"
        script.parent.mkdir()
        script.write_text("raise SystemExit(4)")
        git(origin, "add", "scripts/upgrade_workflows.py")
        git(origin, "commit", "-m", "old")
        git(self.root, "clone", "--no-hardlinks", str(origin), str(checkout))
        script.write_text(
            "import sys\nprint('已更新')\nprint('保留定制', file=sys.stderr)\n"
            "raise SystemExit(1 if sys.argv[1:]==['--siblings','--apply'] else 5)",
            encoding="utf8",
        )
        git(origin, "commit", "-am", "new")
        with patch.object(upgrade, "ROOT", checkout):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                status = upgrade.main(["--siblings", "--apply", "--latest"])
            self.assertEqual(status, 1)
            self.assertEqual(out.getvalue().strip(), "已更新")
            self.assertEqual(err.getvalue().strip(), "保留定制")
            self.assertEqual(script.read_bytes(), (checkout / "scripts/upgrade_workflows.py").read_bytes())
            self.assertFalse(upgrade.update_source())
            git(checkout, "switch", "-c", "feature")
            with self.assertRaisesRegex(ValueError, "master"):
                upgrade.update_source()
            git(checkout, "switch", "master")
            (checkout / "scripts/upgrade_workflows.py").write_text("private edits")
            self.assertEqual(upgrade.main(["--siblings", "--apply", "--latest"]), 2)


if __name__ == "__main__":
    unittest.main()
