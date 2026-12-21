# How to use Tools

| Double-click | What it does |
|---|---|
| `Archive prompts.bat` | Opens a page listing prompts marked `Used:`. Tick them, press **Archive selected**. They move to `Archive/Master Prompts/Claude`, `Codex` or `Unsorted`. Nothing is ever deleted. |
| `Back up to GitHub.bat` | Opens a page with your total backups, last backup and history. Press **Back up now**. |

Press **Quit** on a page when done. The pages only run on your own computer. No AI subscription needed.

## Archiving prompts
1. When you've used a prompt, make its first line: `Used: 2026-12-21 18:48` (or `Used: unknown`). Type it yourself, or ask your AI to add it.
2. Optional second line: `For: Claude` or `For: Codex`. Without it the script guesses from the file or folder name; if it can't tell (ChatGPT, Gemini, …), it goes to `Unsorted`.
3. Open `Archive prompts.bat`, tick, archive. Every move is logged in `Archive/Master Prompts/archive-log.md`.
Wrong move? Drag it back in Obsidian.

## Backing up to GitHub
- **Back up now** checks every file first and **stops without uploading anything** if it finds a file over 95 MB, a file named like a secret (`.env`, `.pem`, `.key`) or text that looks like a key, token or password. It shows the file and line, never the secret.
- History tags: `page` (this button), `auto` (schedule), `manual` (command line).
- `.gitignore` decides what never gets uploaded. Add your own big or private files there.

## Sharing one vault with classmates
Add a line `owner: <your GitHub username>` to `Tools/github_repo.txt`, then invite classmates on GitHub (repo → Settings → Collaborators). They `git clone` your repo, open it in Obsidian, open `Back up to GitHub.bat` and type their GitHub username once. Their backups go to their own branch `work/<username>`, never `main`. Your page lists their branches with a **Review** link; merge them on GitHub when they're good. They press **Get <owner>'s latest** to pull your fixes. Note: free private repos can't lock `main`, so only invite people you trust.

## Optional: automatic backups (in `scripts/`)
- `schedule_backup.bat`: backs up every 2 hours while you're signed in to Windows. Stop it: `schtasks /delete /tn "Vault backup - <vault folder name>" /f`.
- `install_session_end_hook.bat`: only for Claude Code users. Backs up when a Claude Code session in this vault ends.
Do your first backup with the page before turning these on.

## If something goes wrong
- "Python was not found": install Python from python.org and tick "Add python.exe to PATH".
- "Git was not found": install Git for Windows from git-scm.com.
- "Not set up yet": paste your repo URL into `Tools/github_repo.txt`.
- Push failed: check your internet, sign in again, or check the URL.

Made by Tim (BSIT, JRCC). Free to use and share.
