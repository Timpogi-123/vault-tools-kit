"""Archive used master prompts. Same script in every vault (Tim, 2026-12-21).

What it does: finds notes whose FIRST line starts with "Used:" (the marker a session
puts on a prompt once it was sent) and MOVES them into
  Archive/Master Prompts/Claude/   (for Claude)
  Archive/Master Prompts/Codex/    (for Codex)
  Archive/Master Prompts/Unsorted/ (can't tell)
It never deletes anything. Tim deletes archived prompts himself later.

Who owns a prompt: an optional tag "For: Claude" or "For: Codex" on the marker line or
on the next non-empty line wins. Otherwise the FILE NAME decides, then the folder name
(codex, astra, gpt, sol -> Codex; claude -> Claude). Both or neither -> Unsorted.

Safe by default: without --apply it only shows what it WOULD do.
Also lists leftover "Moved on ... to [[...]]" pointer files so Tim can delete them.

Usage (from anywhere):  py archive_used_prompts.py            (preview)
                        py archive_used_prompts.py --apply    (do it)
Python 3.8+, standard library only. Lives in Tools/scripts/; the vault is two folders up.
"""
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

VAULT = Path(__file__).resolve().parents[2]  # Tools/scripts/ -> vault
ARCHIVE = VAULT / "Archive" / "Master Prompts"
SKIP_DIRS = {"archive", ".obsidian", ".git", ".claude", ".agents", "tools", "node_modules"}
MARKER = re.compile(r"^\s*Used:\s*\S", re.I)
FOR_TAG = re.compile(r"\bFor:\s*(Claude|Codex)\b", re.I)
STUB = re.compile(r"^Moved on .* to \[\[(.+?)\]\]", re.I)
MANILA = timezone(timedelta(hours=8))  # Philippines has no daylight saving


def head(path, n=6):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return [next(f, "") for _ in range(n)]
    except OSError:
        return []


def first_nonempty(lines):
    for line in lines:
        if line.strip():
            return line
    return ""


def kind(text):
    """Claude, Codex or None, from words in a name. Whole-word style matches only."""
    text = text.lower()
    claude = "claude" in text
    codex = bool(re.search(r"codex|astra|gpt|(?<![a-z])sol(?![a-z])", text))
    if claude and not codex:
        return "Claude"
    if codex and not claude:
        return "Codex"
    return None


def owner(path, lines):
    tagged = FOR_TAG.search(" ".join(lines[:4]))
    if tagged:
        return tagged.group(1).capitalize()
    if re.search(r"gemini|chatgpt", path.stem.lower()):
        return "Unsorted"  # written for another tool, not Claude or Codex
    # the file name beats the folder it sits in (Codex's prompt can live in Claude/)
    return kind(path.stem) or kind(" ".join(path.relative_to(VAULT).parts[:-1])) or "Unsorted"


def notes():
    for p in VAULT.rglob("*.md"):
        rel = p.relative_to(VAULT)
        if any(part.lower() in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        yield p


def free_name(folder, name):
    dest = folder / name
    i = 2
    while dest.exists():
        dest = folder / f"{Path(name).stem} ({i}){Path(name).suffix}"
        i += 1
    return dest


def scan():
    """Returns (moves, stubs). moves = [(Path, owner)]; stubs = pointer files whose copy exists."""
    moves, stubs = [], []
    for p in notes():
        lines = head(p)
        first = first_nonempty(lines)
        if MARKER.match(first):
            moves.append((p, owner(p, lines)))
        elif STUB.match(first):
            target = VAULT / (STUB.match(first).group(1) + ".md")
            if target.exists():  # only list stubs whose archived copy is really there
                stubs.append(p)
    return moves, stubs


def now_manila():
    return datetime.now(MANILA).strftime("%Y-%m-%d %H:%M")


def move_one(p, who, now):
    """Moves one prompt into Archive. Returns (destination, log line). Never deletes."""
    folder = ARCHIVE / who
    dest = free_name(folder, p.name)
    folder.mkdir(parents=True, exist_ok=True)
    shutil.move(str(p), str(dest))
    return dest, f"- {now}: {p.relative_to(VAULT)} -> {dest.relative_to(VAULT)} ({who})"


def write_log(log):
    note = ARCHIVE / "archive-log.md"
    new = not note.exists()
    with open(note, "a", encoding="utf-8") as f:
        if new:
            f.write("# Archive log\n\nWritten by Tools/scripts/archive_used_prompts.py. One line per move.\n\n")
        f.write("\n".join(log) + "\n")
    return note


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return
    apply = "--apply" in sys.argv
    now = now_manila()
    moves, stubs = scan()
    print(f"Vault: {VAULT}\nManila time: {now}\nMode: {'APPLY' if apply else 'PREVIEW (nothing changes)'}\n")
    if not moves:
        print("No prompts with a 'Used:' line on top outside Archive/.")
    log = []
    for p, who in moves:
        print(f"{who:8} {p.relative_to(VAULT)}  ->  {(ARCHIVE / who).relative_to(VAULT)}/{p.name}")
        if apply:
            log.append(move_one(p, who, now)[1])
    if log:
        print(f"\nMoved {len(log)} file(s). Logged in {write_log(log).relative_to(VAULT)}.")
    elif moves:
        print("\nRun again with --apply to move them.")
    if stubs:
        print("\nLeftover pointer files (safe to delete yourself, the archived copy exists):")
        for s in stubs:
            print("  " + str(s.relative_to(VAULT)))
    if not moves and not stubs:
        print("Nothing to do.")


if __name__ == "__main__":
    main()
