#!/usr/bin/env python3
"""Keep skills/design-router/vendor in step with the upstream repositories it copies from.

    sync.py update [--report FILE]   copy what each source's branch holds now (network)
    sync.py verify [--upstream]      check the copy against sources.json (offline);
                                     --upstream also refetches the pinned commits (network)

A guide is copied byte for byte, except that its SKILL.md is stored as GUIDE.md so that no agent
harness lists it as a skill of its own. A source is refused whole when it holds anything other than
plain .md and .txt files. Needs Python 3.9 or later and git; no other dependencies.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

SKILL_DIR = Path("skills/design-router")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
UPSTREAM_PATH = re.compile(r"[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*")
BRANCH = re.compile(r"[A-Za-z0-9._/-]+")
COMMIT = re.compile(r"[0-9a-f]{40}")
TEXT_SUFFIXES = (".md", ".txt")
MODES = {"100755": "executable file", "120000": "symbolic link", "160000": "submodule"}
HOST = re.compile(r"https?://([A-Za-z0-9.-]+)")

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


def git(*args: str, git_dir: Path | None = None) -> bytes:
    command = ["git"] + (["--git-dir", str(git_dir)] if git_dir else []) + list(args)
    # No user or system config: a public upstream needs none, and none should redirect a fetch.
    env = {
        **os.environ,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ALLOW_PROTOCOL": "https:file",
    }
    # Run from a neutral directory, so no checkout's own git config or credentials apply either.
    done = subprocess.run(command, env=env, capture_output=True, cwd=tempfile.gettempdir())
    if done.returncode:
        raise Refused(f"git {args[0]} failed: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def check_name(path: str) -> None:
    if not all(NAME.fullmatch(part) for part in path.split("/")):
        raise Refused(f"{path}: unexpected file name")
    if not path.lower().endswith(TEXT_SUFFIXES):
        raise Refused(f"{path}: not a .md or .txt file")


def check_text(path: str, data: bytes) -> None:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Refused(f"{path}: not UTF-8 text") from None
    for number, line in enumerate(text.split("\n"), 1):
        for char in line:
            # Control, format and private-use characters: zero-width, bidirectional overrides, tags.
            if char not in "\t\r" and unicodedata.category(char) in ("Cc", "Cf", "Co"):
                raise Refused(f"{path}:{number}: invisible character U+{ord(char):04X}")


def tree(repo: Path, commit: str, path: str) -> list[tuple[str, str, str]]:
    """List (mode, object id, path) for every file at or under one upstream path."""
    listing = git("ls-tree", "-r", "-z", commit, "--", path, git_dir=repo).decode()
    entries = []
    for record in listing.split("\0"):
        if record:
            meta, name = record.split("\t", 1)
            mode, _kind, object_id = meta.split(" ")
            entries.append((mode, object_id, name))
    return entries


def fetch(source: dict, commit: str, scratch: Path) -> Path:
    """Fetch one commit of a source into a bare repository of its own."""
    repo = Path(tempfile.mkdtemp(dir=scratch))
    git("init", "--quiet", "--bare", str(repo))
    git("fetch", "--quiet", "--depth", "1", "--no-tags", "--", source["repo"], commit, git_dir=repo)
    return repo


def upstream_files(source: dict, commit: str, scratch: Path) -> dict[str, bytes]:
    """Return {path under vendor/<id>: content} for one source at one commit."""
    repo = fetch(source, commit, scratch)

    files: dict[str, bytes] = {}
    taken: set[str] = set()

    def take(mode: str, object_id: str, shown: str, dest: str) -> None:
        if mode != "100644":
            raise Refused(f"{shown}: {MODES.get(mode, 'unexpected file mode ' + mode)}")
        if dest.lower() in taken:
            raise Refused(f"{shown}: two files would be stored as {dest}")
        data = git("cat-file", "blob", object_id, git_dir=repo)
        check_text(shown, data)
        taken.add(dest.lower())
        files[dest] = data

    found = tree(repo, commit, source["license"])
    if len(found) != 1 or found[0][2] != source["license"]:
        raise Refused(f"{source['license']}: license file not found upstream")
    take(found[0][0], found[0][1], source["license"], "LICENSE")

    for name, path in source["guides"].items():
        entries = tree(repo, commit, path)
        if not entries:
            raise Refused(f"{path}: not found upstream")
        one_file = len(entries) == 1 and entries[0][2] == path
        for mode, object_id, full in entries:
            inside = "GUIDE.md" if one_file else full[len(path) + 1 :]
            if any(fnmatch.fnmatchcase(inside, pattern) for pattern in source.get("ignore", [])):
                continue
            shown = f"{name}/{inside}"
            check_name(shown)
            if inside == "SKILL.md":
                inside = "GUIDE.md"
            elif inside.rsplit("/", 1)[-1].lower() == "skill.md":
                raise Refused(f"{shown}: a second skill file inside the guide")
            take(mode, object_id, shown, f"{name}/{inside}")
        if f"{name}/GUIDE.md" not in files:
            raise Refused(f"{path}: no SKILL.md upstream")
    return files


def disk_files(top: Path) -> dict[str, bytes]:
    """Read one vendored source from disk, holding it to the same rules as an upstream."""
    files: dict[str, bytes] = {}
    for folder, folders, names in os.walk(top):
        for name in folders + names:
            path = Path(folder, name)
            inside = path.relative_to(top).as_posix()
            if path.is_symlink():
                raise Refused(f"{inside}: symbolic link")
            if name in folders:
                continue
            if path.stat().st_mode & 0o111:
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


def load(path: Path) -> dict:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    for source in manifest["sources"]:
        names = [source["id"], *source["guides"]]
        paths = [source["license"], *source["guides"].values()]
        commit = source.get("commit")
        if (
            not all(NAME.fullmatch(name) for name in names)
            or not all(UPSTREAM_PATH.fullmatch(item) and ".." not in item for item in paths)
            or not BRANCH.fullmatch(source["branch"])
            or (commit is not None and not COMMIT.fullmatch(commit))
        ):
            sys.exit(f"{path}: source {source['id']!r} has a malformed field")
    return manifest


def replace(dest: Path, files: dict[str, bytes]) -> None:
    incoming = Path(tempfile.mkdtemp(dir=dest.parent, prefix=".incoming-"))
    incoming.chmod(0o755)
    for inside, data in files.items():
        target = incoming / inside
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    shutil.rmtree(dest, ignore_errors=True)
    incoming.rename(dest)


def hosts(files: dict[str, bytes]) -> set[str]:
    return {host.lower() for data in files.values() for host in HOST.findall(data.decode())}


def section(source: dict, commit: str, old: dict[str, bytes], new: dict[str, bytes]) -> str:
    """Describe one source's update for the person who reviews it."""
    before = source.get("commit")
    lines = [f"### {source['id']}: {before[:7] if before else 'new'} to {commit[:7]}", ""]
    if source["repo"].startswith("https://github.com/"):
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
                quoted = line.strip()[:160].replace("`", "'")
                notes.append(f"- `{path}:{number}` {', '.join(reasons)}: `{quoted}`")
    lines += ["New lines to read first:", "", *notes] if notes else ["No new line was flagged."]
    fresh = sorted(hosts(new) - hosts(old))
    if fresh:
        lines += ["", "Hosts linked for the first time: " + ", ".join(f"`{host}`" for host in fresh)]
    return "\n".join(lines)


def update(root: Path, report: Path | None) -> int:
    vendor = root / SKILL_DIR / "vendor"
    manifest = load(vendor / "sources.json")
    before = json.dumps(manifest)
    sections, refused = [], False
    with tempfile.TemporaryDirectory() as scratch:
        for source in manifest["sources"]:
            dest = vendor / source["id"]
            try:
                ref = f"refs/heads/{source['branch']}"
                answer = git("ls-remote", "--", source["repo"], ref).decode().split()
                if not answer or not COMMIT.fullmatch(answer[0]):
                    raise Refused(f"branch {source['branch']} not found upstream")
                commit = answer[0]
                try:
                    old = disk_files(dest)
                except Refused:
                    old = {}
                new = upstream_files(source, commit, Path(scratch))
                pinned = source.get("commit")
                if new == old and pinned and tree_hash(new) == source.get("sha256"):
                    # The pin moves only with the text, so an unrelated upstream commit opens no
                    # update. It also moves once upstream has rewritten its history and the pinned
                    # commit can no longer be fetched, or `verify --upstream` would fail for good.
                    try:
                        if commit != pinned:
                            fetch(source, pinned, Path(scratch))
                        print(f"{source['id']}: unchanged")
                        continue
                    except Refused:
                        pass
                replace(dest, new)
                sections.append(section(source, commit, old, new))
                source["commit"], source["sha256"] = commit, tree_hash(new)
                print(f"{source['id']}: now at {commit[:7]}")
            except Refused as why:
                refused = True
                sections.append(f"### {source['id']}: refused\n\nLeft as it was: {why}")
                print(f"{source['id']}: refused: {why}")
    if json.dumps(manifest) != before:
        (vendor / "sources.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if report and sections:
        report.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    return 1 if refused else 0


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


def verify(root: Path, upstream: bool) -> int:
    skill = root / SKILL_DIR
    vendor = skill / "vendor"
    sources = load(vendor / "sources.json")["sources"]
    known = {source["id"] for source in sources} | {"sources.json"}
    problems = [f"vendor/{name}: not listed in sources.json" for name in sorted(set(os.listdir(vendor)) - known)]
    with tempfile.TemporaryDirectory() as scratch:
        for source in sources:
            try:
                files = disk_files(vendor / source["id"])
                if tree_hash(files) != source.get("sha256"):
                    raise Refused("differs from the hash in sources.json")
                if upstream and not source.get("commit"):
                    raise Refused("has no commit in sources.json")
                if upstream and files != upstream_files(source, source["commit"], Path(scratch)):
                    raise Refused(f"differs from upstream at {source['commit'][:7]}")
            except Refused as why:
                problems.append(f"{source['id']}: {why}")
    problems += router_problems(skill, sources)
    for problem in problems:
        print(problem)
    if not problems:
        guides = sum(len(source["guides"]) for source in sources)
        print(f"ok: {guides} guides from {len(sources)} sources")
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent, help=argparse.SUPPRESS)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("update").add_argument("--report", type=Path, help="write the review notes here")
    commands.add_parser("verify").add_argument("--upstream", action="store_true", help="refetch the pinned commits")
    args = parser.parse_args(argv)
    if args.command == "update":
        return update(args.root, args.report)
    return verify(args.root, args.upstream)


if __name__ == "__main__":
    sys.exit(main())
