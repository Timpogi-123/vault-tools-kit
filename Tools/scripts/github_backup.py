"""Back up this vault to its GitHub repo (Tim, 2026-12-21). Same script in every vault.

What it does: git add + commit ("Backup YYYY-MM-DD HH:MM (manual|auto|page)", Manila time) + push, for the
vault (this file lives in Tools/scripts/). It follows .gitignore. Before it commits it checks the staged
files and STOPS if it finds
  - a file over 95 MB (GitHub refuses 100 MB),
  - a file named like a secret (.env, *.pem, *.key, id_rsa),
  - text that looks like a key or token (GitHub, AWS, sk- keys, private key blocks).
It prints the file name, never the secret. Nothing is pushed until the check passes.

The repo URL comes from Tools/github_repo.txt (first line; this file is the ONLY thing
that differs between vaults). Without it, the first run asks for the URL. If Git has no
name/email yet it uses line 3 / line 2 of github_repo.txt if given, else your GitHub username
and its no-reply address (taken from the repo URL), or asks. After the first push it needs no questions.
In --auto and --ui mode it writes what it did to Tools/backup.log (kept out of Git).

Run: double-click Tools/Back up to GitHub.bat (the page), or
     py github_backup.py        (asks when needed)
     py github_backup.py --auto (no questions; for a scheduled task; skips quietly if not set up)
     py github_backup.py --ui   (used by backup_ui.py, the browser page)
     add --update: get the latest main into your branch (classmates) / fetch classmates' branches (owner)

Shared vault: if github_repo.txt has a line "owner: <GitHub username>", only the owner backs up
to main. Everyone else backs up to their own branch work/<their username>, which the owner
reviews and merges. Each computer's username is kept in .git/config (vault.user), never uploaded.
Needs Git for Windows (git --version) and Python 3.8+. Standard library only.
"""
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
VAULT = TOOLS.parent
AUTO = "--auto" in sys.argv          # scheduled task / session-end hook: no prompts at all
UI = "--ui" in sys.argv              # started from backup_ui.py: no typing, but GitHub sign-in window allowed
QUIET = AUTO or UI
SOURCE = "auto" if AUTO else "page" if UI else "manual"
MAX_BYTES = 95 * 1024 * 1024
SECRET_NAMES = re.compile(r"(^|/)(\.env(\..*)?|id_rsa|id_ed25519|[^/]+\.(pem|key|p12|pfx))$", re.I)
SECRET_TEXT = [
    ("GitHub token", re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}")),
    ("AWS key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("API key (sk-)", re.compile(r"\bsk-[A-Za-z0-9_\-]{24,}")),
    ("private key block", re.compile(r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("key/password assignment", re.compile(r"(?i)\b(api[_-]?key|secret|passw(or)?d|token)\b\s*[:=]\s*['\"]?[A-Za-z0-9/+_\-]{16,}")),
]
TEXT_EXT = {".md", ".txt", ".json", ".js", ".py", ".ps1", ".sh", ".bat", ".luau", ".lua", ".php", ".sql", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".html", ".css"}


def say(msg):
    print(msg, flush=True)
    if QUIET:
        stamp = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
        with open(TOOLS / "backup.log", "a", encoding="utf-8") as f:
            f.write(f"{stamp} {msg}\n")


def git(*args, check=True, timeout=None):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0") if AUTO else None  # never wait for typing in --auto
    try:
        r = subprocess.run(["git", *args], cwd=VAULT, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        say(f"git {args[0]} timed out.")
        sys.exit(1)
    if check and r.returncode != 0:
        say(f"git {' '.join(args)} failed:\n{(r.stderr or r.stdout).strip()}")
        sys.exit(1)
    return r


def _cfg():
    f = TOOLS / "github_repo.txt"
    if not f.exists():
        return []
    return [l.strip() for l in f.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip() and not l.startswith("#")]


def config_lines():  # line 1 URL, line 2 email, line 3 name (lines like "owner: x" are skipped)
    return [l for l in _cfg() if not re.match(r"^owner\s*:", l, re.I)]


def owner():  # "owner: <GitHub username>" = shared vault; only the owner backs up to main
    for l in _cfg():
        m = re.match(r"^owner\s*:\s*(\S+)", l, re.I)
        if m:
            return m.group(1)
    return ""


USER_RX = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")


def me():  # this computer's GitHub username, kept in .git/config (never uploaded)
    return git("config", "--local", "vault.user", check=False).stdout.strip() if (VAULT / ".git").exists() else ""


def work_branch():  # "" = back up to the current branch (owner / solo vault)
    own, who = owner(), me()
    if not own or (who and who.lower() == own.lower()):
        return ""
    return f"work/{who}" if who else None  # None = username still needed


def ask(question):
    if QUIET:
        say(f"Not set up yet ({question}). Open Tools/Back up to GitHub.bat and click Back up now once first.")
        sys.exit(0)
    return input(question + " ").strip()


def now_manila():
    return datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")


def setup():
    if not shutil.which("git"):
        say("Git was not found. Install Git for Windows from git-scm.com, then run this again.")
        sys.exit(1)
    cfg = config_lines()
    url = cfg[0] if cfg else ""
    if not url and QUIET and git("remote", "get-url", "origin", check=False).returncode != 0:
        say("Not set up yet: open Tools/github_repo.txt and paste your private repo URL on its first line.")
        sys.exit(0)
    if not (VAULT / ".git").exists():
        git("init", "-b", "main")
        if owner():
            git("config", "--local", "vault.user", owner())  # whoever starts the repo is the owner
        say("Started a new Git repo in this vault.")
    if owner() and not me():
        who = "" if QUIET else ask("Your GitHub username (this shared vault backs you up to your own branch):")
        if not USER_RX.match(who):
            say("Not set up yet: type your GitHub username in the box on the backup page first.")
            sys.exit(0)
        git("config", "--local", "vault.user", who)
    if not (VAULT / ".gitignore").exists():
        say("Warning: no .gitignore in this vault.")
    m = re.search(r"github\.com[/:]([^/]+)/", url)
    user = me() if owner() else (m.group(1) if m else "")  # shared vault: the person on THIS computer
    email = cfg[1] if len(cfg) > 1 and not owner() else (f"{user}@users.noreply.github.com" if user else "")
    name = cfg[2] if len(cfg) > 2 and not owner() else user
    for key, label, default in (("user.name", "Your name for commits:", name),
                                ("user.email", "Your email for commits (GitHub email or its noreply address):", email)):
        if not git("config", key, check=False).stdout.strip():
            git("config", key, default or ask(label))
    if git("remote", "get-url", "origin", check=False).returncode != 0:
        url = url or ask("Paste the URL of your EMPTY private GitHub repo (https://github.com/<you>/<repo>.git):")
        if not re.match(r"^(https://github\.com/|git@github\.com:)", url):
            say("That does not look like a GitHub URL. Nothing saved.")
            sys.exit(1)
        git("remote", "add", "origin", url)


def check_staged():
    names = git("diff", "--cached", "--name-only", "-z").stdout.split("\0")
    problems = []
    for rel in filter(None, names):
        p = VAULT / rel
        if not p.is_file():
            continue
        if SECRET_NAMES.search(rel.replace("\\", "/")):
            problems.append(f"{rel}: file name looks like a secret")
            continue
        size = p.stat().st_size
        if size > MAX_BYTES:
            problems.append(f"{rel}: {size // (1024 * 1024)} MB, over GitHub's limit (add it to .gitignore)")
            continue
        if p.suffix.lower() in TEXT_EXT and size < 2 * 1024 * 1024:
            for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                hit = next((n for n, rx in SECRET_TEXT if rx.search(line)), None)
                if hit:
                    problems.append(f"{rel}:{i}: looks like a {hit}")
                    break
    return problems


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return
    setup()
    branch = work_branch()
    if branch:
        cur = git("branch", "--show-current").stdout.strip()
        if cur != branch:
            exists = git("rev-parse", "--verify", "--quiet", branch, check=False).returncode == 0
            git("switch", branch) if exists else git("switch", "-c", branch)
            say(f"Working on your own branch: {branch}")
    if "--update" in sys.argv:
        return update(branch)
    git("add", "-A")
    problems = check_staged()
    if problems:
        git("reset", check=False)  # unstage everything, nothing is committed
        say("STOPPED. Nothing was committed or pushed. Fix these first:")
        for p in problems:
            say("  - " + p)
        sys.exit(1)
    if not git("diff", "--cached", "--name-only").stdout.strip():
        say("No changes since the last backup.")
        return
    msg = f"Backup {now_manila()} ({SOURCE})"
    git("commit", "-m", msg)
    target = f"HEAD:refs/heads/{branch}" if branch else "HEAD"  # classmates never push to main
    r = git("push", "-u", "origin", target, check=False, timeout=300 if AUTO else None)
    if r.returncode != 0:
        say("Committed on this laptop, but the push failed:\n" + (r.stderr or r.stdout).strip())
        say("Common causes: no internet, not signed in to GitHub (click Back up now on the backup page once), or a wrong repo URL.")
        sys.exit(1)
    say(f"Done: {msg}. Pushed to GitHub" + (f" (branch {branch}, waiting for review)." if branch else "."))


def update(branch):
    """Get the owner's latest main into this classmate's branch. Stops cleanly on a clash."""
    if not branch:
        r = git("fetch", "--prune", "origin", check=False, timeout=120)
        say("Checked GitHub for classmates' work." if r.returncode == 0 else "Could not reach GitHub: " + (r.stderr or "").strip())
        return
    if git("status", "--porcelain").stdout.strip():
        say("You have changes that aren't backed up. Click Back up now first, then get the latest.")
        sys.exit(1)
    r = git("fetch", "origin", "main", check=False, timeout=120)
    if r.returncode != 0:
        say("Could not reach GitHub: " + (r.stderr or "").strip())
        sys.exit(1)
    r = git("merge", "--no-edit", "origin/main", check=False)
    if r.returncode != 0:
        clash = git("diff", "--name-only", "--diff-filter=U", check=False).stdout.split()
        git("merge", "--abort", check=False)
        say(f"Clash with {owner()}'s changes in: {', '.join(clash) or 'some files'}. Nothing was changed. Ask {owner()} to sort it out.")
        sys.exit(1)
    if "Already up to date" in r.stdout:
        say("You already have the latest.")
        return
    git("push", "-u", "origin", f"HEAD:refs/heads/{branch}", check=False, timeout=120)
    say(f"Got {owner()}'s latest changes into {branch}.")


if __name__ == "__main__":
    main()
