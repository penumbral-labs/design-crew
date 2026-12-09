#!/usr/bin/env python3
"""Keep skills/design-router/vendor in step with the upstream repositories it copies from.

    sync.py update [--report FILE]   copy what each source's branch holds now (network)
    sync.py verify [--upstream]      check the copy against sources.json (offline);
                                     --upstream also refetches the pinned commits (network)

A guide is copied byte for byte, except that its entry file (SKILL.md upstream) is stored as GUIDE.md
so that no agent harness lists it as a skill of its own. A source is refused whole when it holds
anything other than plain .md and .txt files.

`update` exits 0 when every source was read, 3 when it finished but refused a source, and with any
other status when it did not finish. It builds the new copy in .vendor-next beside vendor and then
swaps the two folders, keeping the old one as .vendor-previous until the swap is done. If it is
killed, run it again: it first puts things back as they were. Only one update runs in a checkout
at a time.

`verify` exits 0 when the copy is sound and with another status when it is not.

Needs Python 3.9 or later and git, on macOS or Linux; no other dependencies.
"""

from __future__ import annotations

import argparse
import datetime
import fcntl
import fnmatch
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

SKILL_DIR = Path("skills/design-router")
STAGED, RETIRED = ".vendor-next", ".vendor-previous"
REFUSED_A_SOURCE = 3
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
UPSTREAM_PATH = re.compile(r"[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*")
BRANCH = re.compile(r"[A-Za-z0-9._/-]+")
COMMIT = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{64}")
TEXT_SUFFIXES = (".md", ".txt")
MODES = {"100755": "executable file", "120000": "symbolic link", "160000": "submodule"}
HOST = re.compile(r"https?://([A-Za-z0-9.-]+)")
# Characters a reader cannot see and the general categories in hidden_character miss: ignorable
# marks, fillers and selectors. An emoji-style selector is allowed where it shows: after a
# non-ASCII character, or in a keycap such as 1 + selector + U+20E3.
HIDDEN = re.compile(
    "[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2065\u3164\ufe00-\ufe0d\uffa0\ufff0-\ufff8\U000e0000-\U000e0fff]"
    "|(?<![^\x00-\x7f\ufe0e\ufe0f])(?!(?<=[0-9#*])\ufe0f\u20e3)[\ufe0e\ufe0f]"
)

# Lines worth a person's eye in an update. Reported, never refused: a guide may have good reason.
RISKS = [
    (
        "fetches or installs something",
        re.compile(
            r"\b(npx|bunx|uvx|pipx|curl|wget|git clone|pnpm dlx|yarn dlx)\b"
            r"|\b(pip3?|npm|pnpm|yarn|bun|brew|apt|apt-get|cargo|gem) (install|add|i)\b"
        ),
    ),
    (
        "pipes into a shell or decodes",
        re.compile(r"\|\s*(sudo\s+)?(ba|z|fi)?sh\b|base64\s+(-d|--decode)|\beval\b"),
    ),
    (
        "touches agent configuration",
        re.compile(
            r"settings(\.local)?\.json|hooks\.json|\.mcp\.json|mcpServers|(Pre|Post)ToolUse"
            r"|SessionStart|~/\.(claude|cursor|codex|grok|pi|agents)\b"
        ),
    ),
    (
        "touches credentials",
        re.compile(r"~/\.(ssh|aws|gnupg|netrc)\b|(^|[\s`'\"/])\.env\b|\bid_(rsa|ed25519)\b"),
    ),
]


class Refused(Exception):
    """A source, or the vendored copy of one, breaks a rule."""


class GitFailed(Refused):
    """Git itself failed. `gone` says the remote answered that it no longer has the commit asked for."""

    gone = False


class Unusable(Exception):
    """The manifest or the skill folder is in no state to work from."""


def flatten_text(text: object, limit: int = 300) -> str:
    """Put text an upstream controls on one printable line, so it can start nothing of its own."""
    flat = " ".join(str(text).split())
    return "".join(char if char.isprintable() else "?" for char in flat)[:limit]


def quote_text(text: object, limit: int = 160) -> str:
    """Render text an upstream controls as an inert Markdown code span."""
    return "`" + (flatten_text(text, limit).replace("`", "'") or " ") + "`"


def run_git(*args: str, git_dir: Path | None = None) -> bytes:
    command = ["git"] + (["--git-dir", str(git_dir)] if git_dir else []) + list(args)
    # No inherited git settings and no user or system config: a public upstream needs none, and
    # none should redirect a fetch.
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env.update(
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_SYSTEM=os.devnull,
        GIT_TERMINAL_PROMPT="0",
        GIT_ALLOW_PROTOCOL="https:file",
    )
    # Run from a neutral directory, so no checkout's own git config or credentials apply either.
    done = subprocess.run(command, env=env, capture_output=True, cwd=tempfile.gettempdir())
    if done.returncode:
        raise GitFailed(f"git {args[0]} failed: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def check_name(path: str) -> None:
    if not all(NAME.fullmatch(part) for part in path.split("/")):
        raise Refused(f"{path}: unexpected file name")
    if not path.lower().endswith(TEXT_SUFFIXES):
        raise Refused(f"{path}: not a .md or .txt file")


def hidden_character(line: str) -> str | None:
    for char in line:
        # Control, format and private-use characters: zero-width, bidirectional overrides, tags.
        if char != "\t" and unicodedata.category(char) in ("Cc", "Cf", "Co", "Zl", "Zp"):
            return char
    found = HIDDEN.search(line)
    return found.group() if found else None


def check_text(path: str, data: bytes) -> None:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Refused(f"{path}: not UTF-8 text") from None
    # A carriage return belongs to a Windows line ending and nowhere else: alone, it overwrites its own line.
    for number, line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        char = hidden_character(line)
        if char:
            raise Refused(f"{path}:{number}: invisible character U+{ord(char):04X}")


def list_tree(repo: Path, commit: str, path: str) -> list[tuple[str, str, str]]:
    """List (mode, object id, path) for every file at or under one upstream path."""
    # A name that is not UTF-8 decodes to U+FFFD, which no accepted file name contains.
    listing = run_git("ls-tree", "-r", "-z", commit, "--", path, git_dir=repo).decode(errors="replace")
    entries = []
    for record in listing.split("\0"):
        if record:
            meta, name = record.split("\t", 1)
            mode, _kind, object_id = meta.split(" ")
            entries.append((mode, object_id, name))
    return entries


def branch_tip(source: dict) -> str:
    ref = f"refs/heads/{source['branch']}"
    listing = run_git("ls-remote", "--", source["repo"], ref).decode(errors="replace")
    for line in listing.splitlines():
        commit, _, name = line.partition("\t")
        if name == ref and COMMIT.fullmatch(commit):
            return commit
    raise Refused(f"branch {source['branch']} not found upstream")


def fetch_commit(source: dict, commit: str, scratch: Path) -> Path:
    """Fetch one commit of a source into a bare repository of its own."""
    repo = Path(tempfile.mkdtemp(dir=scratch))
    run_git("init", "--quiet", "--bare", str(repo))
    try:
        run_git("fetch", "--quiet", "--depth", "1", "--no-tags", "--", source["repo"], commit, git_dir=repo)
    except GitFailed as why:
        why.gone = f"not our ref {commit}" in str(why)  # how a git server says it has no such commit
        raise
    return repo


def upstream_files(source: dict, commit: str, scratch: Path) -> dict[str, bytes]:
    """Return {path under vendor/<id>: content} for one source at one commit."""
    repo = fetch_commit(source, commit, scratch)

    files: dict[str, bytes] = {}
    claimed: dict[str, tuple[str, bool]] = {}

    def take_file(mode: str, object_id: str, shown: str, dest: str) -> None:
        if mode != "100644":
            raise Refused(f"{shown}: {MODES.get(mode, 'unexpected file mode ' + mode)}")
        # Every folder and file name is claimed in lower case, so nothing here can land on top of
        # something else where the disk ignores case. A folder may be claimed again; a file may not.
        parts = dest.split("/")
        for depth in range(1, len(parts) + 1):
            entry = ("/".join(parts[:depth]), depth == len(parts))
            known = claimed.setdefault(entry[0].lower(), entry)
            if known != entry or (entry[1] and known is not entry):
                raise Refused(f"{shown}: would be stored on top of {known[0]}")
        data = run_git("cat-file", "blob", object_id, git_dir=repo)
        check_text(shown, data)
        files[dest] = data

    found = list_tree(repo, commit, source["license"])
    if len(found) != 1 or found[0][2] != source["license"]:
        raise Refused(f"{source['license']}: license file not found upstream")
    take_file(found[0][0], found[0][1], source["license"], "LICENSE")

    for name, path in source["guides"].items():
        entries = list_tree(repo, commit, path)
        if not entries:
            raise Refused(f"{path}: not found upstream")
        one_file = len(entries) == 1 and entries[0][2] == path
        has_entry = False
        for mode, object_id, full in entries:
            inside = full.rsplit("/", 1)[-1] if one_file else full[len(path) + 1 :]
            if any(fnmatch.fnmatchcase(inside, pattern) for pattern in source.get("ignore", [])):
                continue
            shown = f"{name}/{inside}"
            check_name(shown)
            if one_file or inside == "SKILL.md":
                inside, has_entry = "GUIDE.md", True
            elif inside.rsplit("/", 1)[-1].lower() == "skill.md":
                raise Refused(f"{shown}: a second skill file inside the guide")
            take_file(mode, object_id, shown, f"{name}/{inside}")
        if not has_entry:
            raise Refused(f"{path}: no SKILL.md upstream")
    return files


def disk_files(top: Path) -> dict[str, bytes]:
    """Read one vendored source from disk, holding it to the same rules as an upstream."""
    if top.is_symlink():
        raise Refused("symbolic link")

    def refuse_unreadable(error: OSError) -> None:
        raise Refused(f"a folder cannot be read: {error.strerror}")

    files: dict[str, bytes] = {}
    for folder, folders, names in os.walk(top, onerror=refuse_unreadable):
        if not folders and not names:
            raise Refused(f"{Path(folder).relative_to(top).as_posix()}: empty folder")
        for name in folders + names:
            path = Path(folder, name)
            inside = path.relative_to(top).as_posix()
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode):
                raise Refused(f"{inside}: symbolic link")
            if name in folders:
                continue
            if not stat.S_ISREG(mode):
                raise Refused(f"{inside}: not a regular file")
            if mode & 0o111:
                raise Refused(f"{inside}: executable file")
            if inside != "LICENSE":
                check_name(inside)
                if name.lower() == "skill.md":
                    raise Refused(f"{inside}: a skill file inside vendor")
            data = path.read_bytes()
            check_text(inside, data)
            files[inside] = data
    return files


def tree_hash(files: dict[str, bytes]) -> str:
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(f"{path}\0{hashlib.sha256(files[path]).hexdigest()}\n".encode())
    return digest.hexdigest()


def source_problem(source: object) -> str | None:
    """Say what is wrong with one entry of the manifest, or None when it can be acted on."""
    if not isinstance(source, dict):
        return "is not an object"
    if not all(isinstance(source.get(key), str) and source[key] for key in ("id", "repo", "branch", "license")):
        return "needs an id, a repo, a branch and a license"
    guides, ignore = source.get("guides"), source.get("ignore", [])
    if not isinstance(guides, dict) or not guides or not all(isinstance(path, str) for path in guides.values()):
        return "needs at least one guide"
    if not isinstance(ignore, list) or not all(isinstance(pattern, str) for pattern in ignore):
        return "has an ignore list that is not a list of patterns"
    if not all(NAME.fullmatch(name) for name in (source["id"], *guides)):
        return "has a malformed id or guide name"
    # Guides share a folder with each other and with LICENSE, on disks that may ignore case.
    if len({name.lower() for name in guides} | {"license"}) != len(guides) + 1:
        return "has guide names that would share a folder"
    paths = [source["license"], *guides.values()]
    if not all(UPSTREAM_PATH.fullmatch(path) and ".." not in path for path in paths):
        return "has a malformed upstream path"
    if not BRANCH.fullmatch(source["branch"]):
        return "has a malformed branch"
    commit, digest = source.get("commit"), source.get("sha256")
    if commit is not None and not (isinstance(commit, str) and COMMIT.fullmatch(commit)):
        return "has a malformed commit"
    if digest is not None and not (isinstance(digest, str) and DIGEST.fullmatch(digest)):
        return "has a malformed sha256"
    return None


def load_manifest(vendor: Path) -> dict:
    """Read sources.json, refusing anything `update` or `verify` could not safely act on."""
    path = vendor / "sources.json"
    if vendor.is_symlink() or path.is_symlink():
        raise Unusable(f"{path}: must not be a symbolic link")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as why:
        raise Unusable(f"{path}: {why}") from None
    sources = manifest.get("sources") if isinstance(manifest, dict) else None
    if not isinstance(sources, list) or not sources:
        raise Unusable(f"{path}: needs a list of sources")
    for number, source in enumerate(sources, 1):
        problem = source_problem(source)
        if problem:
            raise Unusable(f"{path}: source {number} {problem}")
    names = [source["id"].lower() for source in sources]
    # A source's folder sits beside sources.json and beside every other source's folder.
    if "sources.json" in names or len(set(names)) != len(names):
        raise Unusable(f"{path}: two sources would share a folder, or one is named sources.json")
    return manifest


def remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif os.path.lexists(path):
        shutil.rmtree(path)


def lock_folder(skill: Path) -> int:
    """Keep the skill folder to one updater at a time. The lock goes when the process does."""
    handle = os.open(skill, os.O_RDONLY)
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(handle)
        raise Unusable("another update is running in this checkout") from None
    return handle


def restore_vendor(vendor: Path) -> None:
    """Put the old copy back if a swap stopped between its two renames."""
    retired = vendor.with_name(RETIRED)
    if os.path.lexists(retired) and not os.path.lexists(vendor):
        retired.rename(vendor)


def clear_staging(vendor: Path) -> None:
    remove_path(vendor.with_name(STAGED))
    remove_path(vendor.with_name(RETIRED))


def write_source(dest: Path, files: dict[str, bytes]) -> None:
    """Replace one source's folder in the staged copy. It stays as it was if a file cannot be written."""
    fresh = Path(tempfile.mkdtemp(dir=dest.parent))  # new and empty, whatever the staged copy holds
    try:
        for inside, data in files.items():
            target = fresh / inside
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    except OSError as why:
        remove_path(fresh)
        raise Refused(f"could not be written: {why.strerror}") from None
    remove_path(dest)
    fresh.chmod(0o755)
    fresh.rename(dest)


def pin_holds(source: dict, tip: str, files: dict[str, bytes], scratch: Path) -> bool:
    """Whether the recorded commit still gives these files under the manifest as it stands."""
    pinned = source.get("commit")
    if not pinned or pinned == tip:
        return bool(pinned)
    try:
        return upstream_files(source, pinned, scratch) == files
    except GitFailed as why:
        if why.gone:
            return False  # upstream rewrote its history, so the pin moves to a commit that exists
        raise  # the recorded commit could not be read this time, which says nothing about it
    except Refused:
        return False  # the manifest changed, and the recorded commit does not fit it


def linked_hosts(files: dict[str, bytes]) -> set[str]:
    return {host.lower() for data in files.values() for host in HOST.findall(data.decode())}


def report_section(source: dict, commit: str, old: dict[str, bytes], new: dict[str, bytes]) -> str:
    """Describe one source's update for the person who reviews it."""
    before = source.get("commit")
    if before == commit:
        lines = [f"### {source['id']}: files put back as they are at {commit[:7]}", ""]
    else:
        lines = [f"### {source['id']}: {before[:7] if before else 'new'} to {commit[:7]}", ""]
    if before != commit and source["repo"].startswith("https://github.com/"):
        where = f"compare/{before}...{commit}" if before else f"tree/{commit}"
        lines += [f"{source['repo']}/{where}", ""]
    changed = sum(1 for path in new if path in old and old[path] != new[path])
    added, removed = len(new.keys() - old.keys()), len(old.keys() - new.keys())
    lines += [f"{changed} files changed, {added} added, {removed} removed.", ""]

    notes = []
    for path in sorted(new):
        known = set(old.get(path, b"").decode().splitlines())
        for number, line in enumerate(new[path].decode().splitlines(), 1):
            reasons = [why for why, pattern in RISKS if pattern.search(line)]
            if reasons and line not in known:
                notes.append(f"- `{path}:{number}` {', '.join(reasons)}: {quote_text(line)}")
    lines += ["New lines to read first:", "", *notes] if notes else ["No new line was flagged."]
    fresh = sorted(linked_hosts(new) - linked_hosts(old))
    if fresh:
        lines += ["", "Hosts linked for the first time: " + ", ".join(f"`{host}`" for host in fresh)]
    return "\n".join(lines)


def copy_sources(manifest: dict, vendor: Path, staged: Path, report: Path | None) -> tuple[bool, bool]:
    """Bring every source in the staged copy up to date. Returns (something changed, a source was refused)."""
    sections, changed, refused = [], False, False
    with tempfile.TemporaryDirectory() as scratch:
        for source in manifest["sources"]:
            try:
                try:
                    old = disk_files(vendor / source["id"])
                except Refused:
                    old = {}
                commit = branch_tip(source)
                new = upstream_files(source, commit, Path(scratch))
                # The pin moves only with the text, so an unrelated upstream commit opens no update.
                recorded = tree_hash(new) == source.get("sha256")
                if recorded and pin_holds(source, commit, new, Path(scratch)):
                    commit = source["commit"]
                if new == old and recorded and commit == source.get("commit"):
                    print(f"{source['id']}: unchanged")
                    continue
                write_source(staged / source["id"], new)
                sections.append(report_section(source, commit, old, new))
                source["commit"], source["sha256"], changed = commit, tree_hash(new), True
                print(f"{source['id']}: now at {commit[:7]}")
            except Refused as why:
                refused = True
                sections.append(f"### {source['id']}: refused\n\nLeft as it was: {quote_text(why, 300)}")
                print(f"{source['id']}: refused: {flatten_text(why)}")
    if report and sections:
        report.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    return changed, refused


def update_sources(root: Path, report: Path | None) -> int:
    skill = root / SKILL_DIR
    vendor = skill / "vendor"
    lock = lock_folder(skill)
    try:
        restore_vendor(vendor)
        manifest = load_manifest(vendor)  # before anything is cleared, so a bad manifest costs nothing
        staged = vendor.with_name(STAGED)
        try:
            clear_staging(vendor)
            shutil.copytree(vendor, staged, symlinks=True)
            changed, refused = copy_sources(manifest, vendor, staged, report)
            if changed:
                (staged / "sources.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
                vendor.rename(vendor.with_name(RETIRED))
                staged.rename(vendor)
        finally:
            restore_vendor(vendor)
            clear_staging(vendor)
    finally:
        os.close(lock)
    return REFUSED_A_SOURCE if refused else 0


def folder_problems(skill: Path) -> list[str]:
    """The folder that gets installed must hold one skill file, its license, a check date, no link and no leftovers."""
    if skill.is_symlink():
        return ["the skill folder is a symbolic link"]
    problems = [] if (skill / "LICENSE").is_file() else ["LICENSE: missing from the skill folder"]
    try:
        written = (skill / "last-check.txt").read_text(encoding="utf-8")
        dated = re.fullmatch(r"\d{4}-\d\d-\d\d\n", written) and datetime.date.fromisoformat(written.strip())
    except (OSError, ValueError):
        dated = None
    if not dated:
        problems.append("last-check.txt: must hold the date of the last completed check, as YYYY-MM-DD")
    problems += [
        f"{name}: an update did not finish; run update again"
        for name in (STAGED, RETIRED)
        if os.path.lexists(skill / name)
    ]

    def note_unreadable(error: OSError) -> None:
        problems.append(f"{error.filename}: cannot be read")

    for folder, folders, names in os.walk(skill, onerror=note_unreadable):
        for name in folders + names:
            path = Path(folder, name)
            inside = path.relative_to(skill).as_posix()
            if path.is_symlink():
                problems.append(f"{inside}: symbolic link")
            elif name.lower() == "skill.md" and inside != "SKILL.md":
                problems.append(f"{inside}: a second skill file")
    return problems


def router_problems(skill: Path, sources: list[dict]) -> list[str]:
    """The router must be a loadable skill that names exactly the guides that are bundled."""
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    head = re.match(r"---\n(.*?)\n---\n", text, re.S)
    front = head.group(1) if head else ""
    problems = []
    if not re.search(r"^name: design-router$", front, re.M):
        problems.append("SKILL.md: frontmatter must name the skill design-router")
    description = re.search(r"^description: (.+)$", front, re.M)
    if not description or len(description.group(1)) > 1024:
        problems.append("SKILL.md: frontmatter needs a one-line description of at most 1024 characters")
    named = set(re.findall(r"vendor/([\w.-]+/[\w.-]+)/GUIDE\.md", text))
    bundled = {f"{source['id']}/{guide}" for source in sources for guide in source["guides"]}
    problems += [f"SKILL.md names vendor/{item}, which is not bundled" for item in sorted(named - bundled)]
    problems += [f"SKILL.md never names vendor/{item}" for item in sorted(bundled - named)]
    return problems


def source_on_disk(vendor: Path, source: dict) -> dict[str, bytes]:
    """Read one source's folder, refusing it unless it is what sources.json records."""
    if not source.get("commit") or not source.get("sha256"):
        raise Refused("has no commit or hash in sources.json; run update")
    files = disk_files(vendor / source["id"])
    guides = set(source["guides"])
    expected = {"LICENSE"} | {f"{guide}/GUIDE.md" for guide in guides}
    if not expected <= files.keys() or {path.split("/")[0] for path in files} != {"LICENSE"} | guides:
        raise Refused("does not hold exactly the guides sources.json lists")
    if tree_hash(files) != source["sha256"]:
        raise Refused("differs from the hash in sources.json")
    return files


def verify_copy(root: Path, upstream: bool) -> int:
    skill = root / SKILL_DIR
    vendor = skill / "vendor"
    sources = load_manifest(vendor)["sources"]
    known = {source["id"] for source in sources} | {"sources.json"}
    problems = folder_problems(skill)
    problems += [f"vendor/{name}: not listed in sources.json" for name in sorted(set(os.listdir(vendor)) - known)]
    with tempfile.TemporaryDirectory() as scratch:
        for source in sources:
            try:
                files = source_on_disk(vendor, source)
                if upstream and files != upstream_files(source, source["commit"], Path(scratch)):
                    raise Refused(f"differs from upstream at {source['commit'][:7]}")
            except Refused as why:
                problems.append(f"{source['id']}: {why}")
    problems += router_problems(skill, sources)
    for problem in problems:
        print(flatten_text(problem))
    if not problems:
        guides = sum(len(source["guides"]) for source in sources)
        print(f"ok: {guides} guides from {len(sources)} sources")
    return 1 if problems else 0


def run_cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent, help=argparse.SUPPRESS)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("update").add_argument("--report", type=Path, help="write the review notes here")
    commands.add_parser("verify").add_argument("--upstream", action="store_true", help="refetch the pinned commits")
    args = parser.parse_args(argv)
    try:
        if args.command == "update":
            return update_sources(args.root, args.report)
        return verify_copy(args.root, args.upstream)
    except (Unusable, OSError) as why:
        print(flatten_text(why), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(run_cli())
