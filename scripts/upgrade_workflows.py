"""批量升级已识别的工作流副本。默认只预览，绝不调用项目自己的安装脚本。"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import runpy
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / ".workflow-updates"
CORE = ("plan-spec", "plan-breakdown", "execute-implement", "verify-test",
        "verify-review", "observe-session", "improve-retro")
LAYOUTS = ("skills", ".agents/skills", ".claude/skills", ".cursor/skills", ".codex/skills")
SKIP = {"node_modules", "vendor", "dist", "build", "archive", "archives", "backup",
        "backups", "local-artifacts", "worktrees", "test", "tests", "fixtures", "target",
        "cache", "venv", "envs", "env", "__pycache__", "data", "output", "outputs", "备份", "归档"}


def git(*args, data=None):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    return subprocess.run(
        ["git", *args], cwd=ROOT, input=data, capture_output=True, env=env, check=True,
        timeout=90, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    ).stdout


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def update_source():
    """只允许已配置 origin 的干净 master 快进。失败时不退回旧版分发。"""
    require(git("branch", "--show-current").strip() == b"master", "请先切到工作流 master")
    require(not git("status", "--porcelain", "--untracked-files=no"), "工作流库有已跟踪修改")
    git("fetch", "--no-tags", "origin", "refs/heads/master")
    target = git("rev-parse", "FETCH_HEAD").strip().decode()
    if git("rev-parse", "HEAD").strip().decode() != target:
        git("merge-base", "--is-ancestor", "HEAD", target)
        git("merge", "--ff-only", "--no-overwrite-ignore", target)
        require(git("rev-parse", "HEAD").strip().decode() == target, "快进后源版本不一致")
        return True
    return False


def info(path):
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def linked(s):
    return s and (stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400)


def directory(path):
    """仅信任逐层核过的实体目录，包括待新建文件的父目录。"""
    for p in reversed((path, *path.parents)):
        s = info(p)
        if s is None:
            return False
        require(not linked(s) and stat.S_ISDIR(s.st_mode), f"非实体目录 {p}")
    return True


def read(path):
    if not directory(path.parent):
        return None
    s = info(path)
    if s is None:
        return None
    require(stat.S_ISREG(s.st_mode) and not linked(s) and s.st_nlink == 1
            and s.st_size <= 8 * 1024**2, f"非普通文件、硬链接或文件过大 {path}")
    return path.read_bytes()


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def normalized(data):
    return digest(data.replace(b"\r\n", b"\n") if b"\0" not in data else data)


def source():
    """复用正式分发清单。只认主线同路径出现过的内容，忽略文本换行格式差异。"""
    head = git("rev-parse", "HEAD").decode().strip()
    paths = ["skills", "templates", "reference/*.md", "docs/e2e-verify-guide.md",
             "scripts/sync-skills.py"]
    require(not git("status", "--porcelain", "--untracked-files=all", "--", *paths),
            "工作流源或依赖有未提交内容")
    sync = runpy.run_path(str(ROOT / "scripts/sync-skills.py"))
    skills = list(sync["iter_skill_dirs"](ROOT / "skills"))
    require(set(CORE) <= {p.name for p in skills}, "核心技能不齐")
    names = {p.relative_to(ROOT).as_posix() for d in skills for p in d.rglob("*") if p.is_file()}
    for folder, fn in (("templates", "referenced_templates"), ("reference", "referenced_references"),
                       ("docs", "referenced_shared_docs")):
        for name in sync[fn](skills):
            require(Path(name).name == name and ":" not in name, "不安全的依赖名称")
            names.add(folder + "/" + name)
    files = {}
    for name in sorted(names):
        data = read(ROOT / name)
        require(data is not None, "源缺少 " + name)
        files[name] = data
    raw = git("-c", "core.quotePath=false", "log", "--first-parent", "--format=", "--raw", "--no-abbrev", "--no-renames",
              head, "--", *paths)
    by_id = defaultdict(set)
    for row in raw.splitlines():
        meta, _, path = row.partition(b"\t")
        name = path.decode("utf8")
        if name in files and meta.split()[1] in (b"100644", b"100755"):
            by_id[meta.split()[3]].add(name)
    body = git("cat-file", "--batch", data=b"".join(k+b"\n" for k in by_id))
    pos, known = 0, defaultdict(set)
    versions = {}
    for key, names in by_id.items():
        end = body.index(b"\n", pos)
        oid, kind, size = body[pos:end].split()
        require(oid == key and kind == b"blob", "无法核验上游历史")
        pos = end + 1
        value = normalized(body[pos:pos+int(size)])
        versions[key] = value
        pos += int(size) + 1
        for name in names:
            known[name].add(value)
    current = {}
    for row in git("ls-tree", "-r", "-z", head, "--", "skills", "templates", "reference", "docs").split(b"\0"):
        if row:
            meta, _, filename = row.partition(b"\t")
            current[filename.decode()] = meta.split()[2]
    for name, data in files.items():
        require(current.get(name) in versions and normalized(data) == versions[current[name]]
                and normalized(data) in known[name], "未确认的源文件 " + name)
    return head, files, known


def layouts(project):
    """只认已有入口。指向本库的整体联接只计数，不经联接写入。"""
    copies, shared = [], []
    for base in LAYOUTS:
        folder = project / base
        if not directory(folder.parent):
            continue
        for path in (folder, folder / "vibe-coding", folder / "vibe-coding-playbook"):
            s = info(path)
            if not s:
                continue
            if linked(s):
                require(path.resolve(strict=True) == ROOT / "skills", f"未知联接 {path}")
                shared.append(path.relative_to(project).as_posix())
                if path == folder:
                    break
                continue
            if not stat.S_ISDIR(s.st_mode):
                continue
            found = [n for n in CORE if info(path/n)]
            if not found:
                continue
            require(len(found) == len(CORE) and all(read(path/n/"SKILL.md") for n in CORE),
                    f"核心技能不完整 {path}")
            copies.append(path.relative_to(project).as_posix())
    return copies, shared


def inspect(project, files, known):
    copies, shared = layouts(project)
    targets, changes = {}, {}
    if copies:
        for name, data in files.items():
            keys = [prefix+name[6:] for prefix in copies] if name.startswith("skills/") else [name]
            for rel in keys:
                prev = read(project/rel)
                targets[rel] = data
                if prev == data:
                    continue
                require(prev is None or normalized(prev) in known[name], f"保留本地定制 {rel}")
                changes[rel] = prev
    return copies, shared, targets, changes


def replace(path, old, new):
    """同目录独占暂存，提交前复核；只撤回本次新建且内容仍一致的文件。"""
    require(read(path) == old, f"文件已变化 {path}")
    if new is None:
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    require(directory(path.parent), "目标目录异常")
    fd, temp = tempfile.mkstemp(dir=path.parent)
    staged = Path(temp)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(new)
        require(read(path) == old, f"写入前文件已变化 {path}")
        if old is None:
            # Windows 重命名自带排他检查，不依赖目标卷支持硬链接。
            if os.name == "nt":
                staged.rename(path)
            else:
                staged.chmod(0o644)
                os.link(staged, path)
                try:
                    staged.unlink()
                except OSError:
                    if staged.samefile(path):
                        path.unlink()
                    raise
        else:
            staged.chmod(stat.S_IMODE(path.stat().st_mode))
            os.replace(staged, path)
    except BaseException:
        staged.unlink(missing_ok=True)
        raise


def save_json(path, value):
    with path.open("x", encoding="utf8") as out:
        json.dump(value, out, ensure_ascii=False, indent=2)


def install(project, targets, changes, backup, head):
    manifest = {}
    backup.mkdir()
    for rel, old in changes.items():
        if old is not None:
            dest = backup / "before" / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(old)
            require(read(dest) == old, "备份不一致")
        manifest[rel] = {"before": digest(old), "after": digest(targets[rel])}
    save_json(backup/"manifest.json", {"project":str(project), "source":head, "changes":manifest})
    written = []
    try:
        for rel, old in changes.items():
            replace(project/rel, old, targets[rel])
            written.append(rel)
        for rel, data in targets.items():
            require(read(project/rel) == data, "回读不一致 " + rel)
    except BaseException as error:
        failed = []
        for rel in reversed(written):
            try:
                replace(project/rel, targets[rel], changes[rel])
            except (OSError, ValueError):
                failed.append(rel)
        if failed:
            raise ValueError(f"需人工恢复 {failed}，备份 {backup}") from error
        raise



def discover(root):
    """只进入指定容器的四层普通子目录，遇到项目边界即停止。"""
    require(root.parent != root and root != Path.home() and directory(root),
            f"请指定独立项目集合目录 {root}")
    require(root != ROOT and info(root / ".git") is None, "请用 --project 指定单个仓库")
    pending = [(root, 0)]
    while pending:
        parent, depth = pending.pop()
        for path in sorted(parent.iterdir()):
            if path == ROOT or path.name.startswith(".") or path.name.casefold() in SKIP:
                continue
            s = info(path)
            if not s or linked(s) or not stat.S_ISDIR(s.st_mode):
                continue
            repo = info(path/".git")
            if repo and (linked(repo) or not stat.S_ISDIR(repo.st_mode)):
                continue
            try:
                copies, shared = layouts(path)
            except (OSError, ValueError):
                yield path  # 统一在逐项目预检中报告原因
                continue
            if copies or shared:
                yield path
            elif not repo and depth < 3:
                pending.append((path, depth+1))


def batch(args):
    head, files, known = source()
    print(f"源 {head} · {'执行' if args.apply else '预览'}")

    def physical(path):
        absolute = path.absolute()
        require(directory(absolute), f"目录不存在 {absolute}")
        return absolute.resolve(strict=True)

    projects = set()
    for path in args.project:
        try:
            projects.add(physical(path))
        except (ValueError, OSError):
            projects.add(path.absolute())  # 逐项目报告缺失或不安全路径
    roots = ([ROOT.parent] if args.siblings else []) + args.root
    for path in roots:
        projects.update(discover(physical(path)))
    records = []
    run = None
    for path in sorted(projects):
        item = {"path": str(path)}
        records.append(item)
        try:
            require(directory(path) and path == path.resolve(strict=True) and
                    path != ROOT and path not in ROOT.parents, "项目路径无效")
            repo = info(path/".git")
            require(not repo or (not linked(repo) and stat.S_ISDIR(repo.st_mode)), "跳过独立工作树")
            require(not (info(path/"scripts/sync-skills.py") and info(path/"skills/plan-spec")),
                    "疑似另一份工作流源库，跳过")
            copies, shared, targets, changes = inspect(path, files, known)
            require(copies or shared, "未识别到完整安装")
            item.update(copies=copies, shared=shared, files=len(targets), changes=len(changes))
            status = "共享源，未写入或校验项目本地依赖" if not copies else "已一致"
            if changes:
                status = "可更新"
                if args.apply:
                    if run is None:
                        directory(RUNS)
                        RUNS.mkdir(exist_ok=True)
                        ignore = RUNS / ".gitignore"
                        if info(ignore) is None:
                            with ignore.open("x", encoding="utf8") as out:
                                out.write("*\n")
                        require((read(ignore) or b"").strip() == b"*", "请检查备份目录的忽略规则")
                        run = RUNS / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                        run.mkdir()
                        print("差异备份与核验记录", run)
                    backup = run / str(len(records))
                    item["backup"] = backup.name
                    install(path, targets, changes, backup, head)
                    status = "已更新"
            item["status"] = status
            print(f"[{status}] {path} · 副本 {len(copies)} · 联接 {len(shared)}"
                  f" · 目标 {len(targets)} · 差异 {len(changes)}")
        except (ValueError, OSError) as exc:
            item.update(status="受阻", error=str(exc))
            print(f"[受阻] {path} · {exc}")
    if run:
        save_json(run/"summary.json", {"source":head, "projects":records})
    blocked = sum(r["status"] == "受阻" for r in records)
    print(f"识别 {len(records)} 个项目，受阻 {blocked} 个")
    return 1 if blocked else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--project", type=Path, action="append", default=[], help="项目根目录，可重复")
    parser.add_argument("--root", type=Path, action="append", default=[], help="项目集合目录，可重复")
    parser.add_argument("--siblings", action="store_true", help="搜索工作流库同级项目")
    parser.add_argument("--apply", action="store_true", help="写入已识别且无冲突的副本")
    parser.add_argument("--latest", action="store_true", help="先从 origin/master 快进源库，需 --apply")
    args = parser.parse_args(argv)
    if not (args.siblings or args.root or args.project) or (args.latest and not args.apply):
        parser.error("请指定范围，--latest 只能与 --apply 一起用")
    try:
        if args.latest and update_source():
            # 快进后按新版本执行，避免新旧清单混用。
            params = sys.argv[1:] if argv is None else argv
            # Windows 后台启动不保证继承控制台，显式接回新版本的结果和错误。
            result = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(ROOT/"scripts/upgrade_workflows.py"),
                 *(s for s in params if s != "--latest")],
                capture_output=True, encoding="utf8", errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            sys.stdout.write(result.stdout)
            sys.stderr.write(result.stderr)
            return result.returncode
        return batch(args)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print("升级中止", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
