#!/usr/bin/env python3
# license:GPLv3+
"""Keeps material out of this public repository that doesn't belong here. The rule itself is in CLAUDE.md, "Hard rule".

  public_guard.py install             put the pre-push hook into this clone (covers all its worktrees)
  public_guard.py range <revs...>     check commits, for example:  range HEAD --not --remotes=upstream
  public_guard.py text <file or ->    check a text before it goes out: pull request, release, issue
  public_guard.py hook <name> <url>   what the pre-push hook calls; reads the pushed refs from stdin

It looks at the fork's own commits: every path they touch, every line they add, their messages, tags and author
addresses. A finding names the commit, the file and the rule, never the text itself, because CI logs are public too.
Exit code 0: clean. 1: something must not be published. 2: the check could not run, which also stops a push.

Two settings stay outside the repository, in the clone:
  git config --add publicguard.unchecked <url>   a remote that is not public; pushes to it are not checked
  <git dir>/public-guard-words.txt               more forbidden words, one regular expression per line
"""
import hashlib, os, pathlib, re, shutil, subprocess, sys

VERSION = 2  # raise it with every change: install never replaces a newer copy by an older one

# A new folder under .claude/skills is refused until the owner adds it here.
SKILLS = {"release-vpx", "status-vpx", "sync-vpx"}
CLAUDE_FILES = {".claude/.gitignore", ".claude/settings.json"}

# Files that belong to a table, a machine or a camera, not to a source repository. Other binary files are refused too.
FILE_TYPES = re.compile(r"(?i)\.(?:vpx|vpt|directb2s|pup|puppack|pov|nv|nvram|rom|img|iso|raw|zip|7z|rar|gz|apk|exe|dll|jpe?g|heic|webp|gif|mp3|mp4|mov|mkv|webm|ogg|flac|wav|pdf|docx?|xlsx?|glb|obj|stl|blend)$")
FILE_TYPES_OK = re.compile(r"^src/ui/(?:win/)?res/[\w-]+\.(?:wav|ico|bmp|png)$")
# The fork adds new files only here. Anything else (docs/, tools/, tables/, the top folder ...) needs the owner's yes.
NEW_OK = re.compile(r"^(?:src|tests|make|platforms|plugins|third-party|\.github|\.claude)/|^CLAUDE\.md$")
PUBLIC = {"github.com/garybrowndev/vpinball", "github.com/vpinball/vpinball"}

MAIL = "private mail address"
RULES = {
    "home network address": r"\b(?:192\.168|10\.(?![6-9]\.)\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.(?:\d{1,3}\b(?!\.\d)|x\b)",
    "hardware address": r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b",
    "Windows user ID": r"\bS-1-5-21-\d+",
    "administrator share": r"(?:\\\\|(?<!:)//)[\w.<>-]+[\\/]{1,2}[A-Za-z]\$",
    "user folder with a name": r"(?i)(?:\b[a-z]:|/mnt/[a-z]|/[a-z])[\\/]+users[\\/]+(?!(?:public|default|user|username|you|name|me)\b(?!\.)|runner)[a-z]",
    MAIL: r"(?i)(?<![\w.+-])[\w.+-]+@(?:gmail|googlemail|outlook|hotmail|live|yahoo|icloud|proton(?:mail)?)\.\w+",
    "password or token": r"\bgh[pousr]_[A-Za-z0-9]{20,}|\bgithub_pat_\w{20,}|\bsk-[A-Za-z0-9-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY",
}
CREDIT = re.compile(r"(?i)copyright|\(c\)|licen[cs]e|\bauthors?\b|SPDX-")  # such a line may name an address
MAIL_OK = re.compile(r"(?i)@users\.noreply\.github\.com$|^noreply@(?:github|anthropic)\.com$|@gmail\.com$")  # no work addresses
START, END = "\x01public-guard-commit\x01", "\x01public-guard-diff\x01"


def git(*args, ok=(0,)):
    p = subprocess.run(["git", *args], capture_output=True, env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"})
    if p.returncode not in ok:
        raise RuntimeError(f"'git {' '.join(args[:3])}' failed: {p.stderr.decode('utf8', 'replace').strip()}")
    return p.stdout.decode("utf8", "replace")


def git_dir():
    return pathlib.Path(git("rev-parse", "--path-format=absolute", "--git-common-dir").strip())


def rules():
    r = {k: re.compile(v) for k, v in RULES.items()}
    words = git_dir() / "public-guard-words.txt"
    if words.exists():
        for n, line in enumerate(words.read_text("utf-8-sig").splitlines(), 1):
            if line.strip() and not line.startswith("#"):
                r[f"private word (line {n} of the local list)"] = re.compile(line.strip(), re.I)
    return r


def broken(checks, lines):
    """Names of the rules that these lines break."""
    text = "\n".join(lines)
    return [rule for rule, rx in checks.items() if (any(rx.search(x) and not CREDIT.search(x) for x in lines) if rule == MAIL and rx.search(text) else rx.search(text))]


def path_problem(path):
    parts = path.lower().split("/")
    if parts[-1] == "skill.md" and ".claude" not in parts:
        return "skill outside .claude/skills"
    if ".claude" in parts:
        rest = parts[parts.index(".claude") + 1:]
        if rest[:1] == ["skills"]:
            if len(rest) < 2 or rest[1] not in SKILLS:
                return "skill folder that is not on the list of public skills"
        elif path not in CLAUDE_FILES:
            return "file in .claude that is not on the public list"
    if FILE_TYPES.search(path) and not FILE_TYPES_OK.search(path):
        return "file type that does not belong in a source repository"
    return None


def check_tree(tip):
    """The .claude folders of one commit as they are now: quick, and it also sees what came in long ago."""
    names = git("ls-tree", "-r", "-z", "--name-only", tip).split("\0")
    return sorted({(tip[:9], n, path_problem(n)) for n in names if ".claude/" in n.lower() and path_problem(n)})


def check(revs):
    """-> (number of commits, sorted findings)"""
    checks, found, count = rules(), set(), 0
    # --cc shows what a merge itself changed, not what it brings in from the other side.
    log = git("-c", "core.quotepath=off", "-c", "log.showRoot=true", "log", "--cc", "-U0", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "--src-prefix=a/", "--dst-prefix=b/",
              "--format=" + (START + "%h%x00%ae%x00%ce%x00%B" + END).replace("\x01", "%x01"), *revs, "--")
    for part in log.split(START)[1:]:
        head, _, diff = part.partition(END)
        commit, author, committer, message = head.split("\x00", 3)
        count += 1
        for who, mail in (("author", author), ("committer", committer)):
            if not MAIL_OK.search(mail):
                found.add((commit, f"({who})", "mail address that is neither GitHub's hidden one nor a private Gmail address"))
        found |= {(commit, "(message)", rule) for rule in broken(checks, message.split("\n"))}
        path, plus, header, deleted, added = "", 1, True, False, []

        def finish():
            if path:
                found.update((commit, path, rule) for rule in broken(checks, added) + broken(checks, [path]))
            added.clear()

        for line in diff.split("\n"):
            if line.startswith("diff --"):
                finish()
                m = re.match(r"diff --git a/(.*) b/\1$", line) or re.match(r'diff --(?:cc|combined) ([^"].*)$', line)
                path, header, deleted = (m.group(1) if m else line), True, False
                if not m:
                    found.add((commit, line, "file name with quotes or control characters, cannot be checked"))
            elif line.startswith("@@"):  # '@@' for one parent, '@@@' for two ...
                header, plus = False, len(line) - len(line.lstrip("@")) - 1
            elif header:
                if line.startswith("deleted file"):
                    deleted = True
                    found.discard((commit, path, path_problem(path)))  # in a merge 'index' comes before 'deleted file'
                elif line.startswith("new file") and not NEW_OK.search(path):
                    found.add((commit, path, "new file in a folder where the fork adds nothing"))
                if line.startswith(("index ", "new file")) and not deleted and path_problem(path):
                    found.add((commit, path, path_problem(path)))
                elif line.startswith("Binary files") and not deleted and not FILE_TYPES_OK.search(path):
                    found.add((commit, path, "binary file, cannot be checked"))
            elif "+" in line[:plus]:
                added.append(line[plus:])
        finish()
    return count, sorted(found)


def report(count, found, where):
    if not found:
        print(f"public guard: {count} commits clean{where}")
        return 0
    print(f"public guard: {len(found)} findings{where}. This repository is PUBLIC, see \"Hard rule\" in CLAUDE.md.", file=sys.stderr)
    for commit, path, rule in found[:40]:
        print(f"  {commit}  {path}: {rule}", file=sys.stderr)
    if len(found) > 40:
        print(f"  ... and {len(found) - 40} more", file=sys.stderr)
    return 1


def norm(url):
    url = re.sub(r"^(?:[a-z+]+://)?(?:[^@/]*@)?", "", url.strip().replace("\\", "/").lower())
    return re.sub(r"(?:\.git)?/*$", "", url.replace("github.com:", "github.com/"))


def known_clean():
    """Tips that this version of the script, with this word list, has already checked here. Never trusts what origin has."""
    words, f = git_dir() / "public-guard-words.txt", git_dir() / "public-guard-clean.txt"
    key = hashlib.sha256(pathlib.Path(__file__).read_bytes() + (words.read_bytes() if words.exists() else b"")).hexdigest()
    old = f.read_text("utf8").split() if f.exists() else []
    return f, key, [x for x in old[1:] if subprocess.run(["git", "cat-file", "-e", x + "^{commit}"], capture_output=True).returncode == 0] if old[:1] == [key] else []


def hook(remote, url):
    if norm(url) in {norm(u) for u in git("config", "--get-all", "publicguard.unchecked", ok=(0, 1)).splitlines()} - PUBLIC:
        return 0
    status, checks, (cache, key, clean) = 0, rules(), known_clean()
    for line in sys.stdin.buffer.read().decode("utf8", "replace").splitlines():
        local_ref, local, remote_ref, old = line.rsplit(" ", 3)
        if not local.strip("0"):
            continue  # a deletion publishes nothing
        quick = {(local[:9], "(name of the branch or tag)", rule) for rule in broken(checks, [remote_ref])}
        if git("cat-file", "-t", local).strip() == "tag":
            head, _, message = git("cat-file", "tag", local).partition("\n\n")
            quick |= {(local[:9], "(tag message)", rule) for rule in broken(checks, message.split("\n"))}
            tagger = re.search(r"^tagger .*<(.*)>", head, re.M)
            if tagger and not MAIL_OK.search(tagger.group(1)):
                quick.add((local[:9], "(tagger)", "mail address that is neither GitHub's hidden one nor a private Gmail address"))
        quick |= set(check_tree(local))
        if quick:  # no need to read all its history
            status |= report(1, sorted(quick), f" on the way to {remote_ref}")
            continue
        count, found = check([local, "--not", "--remotes=upstream", *clean])
        status |= report(count, found, f" on the way to {remote_ref}")
        if not found:
            clean = [git("rev-parse", local + "^{commit}").strip(), *clean][:50]
            cache.write_text("\n".join([key, *clean]), "utf8")
    if status:
        print("\nPush refused. Do not use --no-verify, and do not loosen a rule: ask the owner.\n"
              "- Deleting the file in a new commit does not help, because the old commit would be published too. Start a new\n"
              "  branch from origin/integration and bring over only what belongs here.\n"
              "- If the commits are the original project's own: git fetch upstream, then push again.", file=sys.stderr)
    return status


def install():
    hooks = pathlib.Path(git("rev-parse", "--path-format=absolute", "--git-path", "hooks").strip())  # respects core.hooksPath
    hooks.mkdir(parents=True, exist_ok=True)
    target, copy = hooks / "pre-push", hooks / "public_guard.py"  # a copy, so that branches without this file are covered too
    if target.exists() and "public_guard" not in target.read_text("utf8", "replace"):
        print(f"public guard: {target} exists and is not mine, nothing changed", file=sys.stderr)
        return 2
    there = re.search(r"^VERSION = (\d+)", copy.read_text("utf8", "replace"), re.M) if copy.exists() else None
    if there and int(there.group(1)) > VERSION:
        print(f"public guard: version {there.group(1)} is installed and newer than this one ({VERSION}), nothing changed")
        return 0
    shutil.copyfile(__file__, copy)
    target.write_text('#!/bin/sh\n# public_guard: checks what is about to become public. Installed by .github/scripts/public_guard.py install\n'
                      'here=$(dirname "$0")\n'
                      'for p in python3 python py; do\n   if "$p" -c "import sys; sys.exit(sys.version_info < (3, 8))" >/dev/null 2>&1; then exec "$p" "$here/public_guard.py" hook "$@"; fi\ndone\n'
                      'echo "public guard: no Python 3 found, push refused because nothing could be checked" >&2\nexit 1\n', "utf8", newline="\n")
    target.chmod(0o755)
    print(f"public guard: version {VERSION} installed in {hooks}")
    return 0


def main(a):
    if a == ["install"]:
        return install()
    if a[:1] == ["range"] and len(a) > 1:
        tips = {t for t in git("rev-parse", "--revs-only", *a[1:]).split() if not t.startswith("^")}
        if not tips:
            raise RuntimeError("no commit to check in: " + " ".join(a[1:]))
        count, found = check(a[1:])
        return report(count, [f for t in sorted(tips) for f in check_tree(t)] + found, "")
    if a[:1] == ["text"] and len(a) == 2:
        text = (sys.stdin.buffer.read() if a[1] == "-" else pathlib.Path(a[1]).read_bytes()).decode("utf8", "replace")
        found = broken(rules(), text.splitlines())
        print("public guard: text clean" if not found else "public guard: this text must not go out: " + ", ".join(found))
        return bool(found)
    if a[:1] == ["hook"] and len(a) == 3:
        return hook(a[1], a[2])
    print(__doc__)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:  # whatever goes wrong: say so and let nothing through
        print(f"public guard: could not run, so nothing was checked and nothing goes out: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(2)
