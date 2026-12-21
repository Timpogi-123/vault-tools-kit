# Vault Tools Kit

**Download:** click the green **Code** button above → **Download ZIP**, then unzip it.

## Setup (about 10 minutes)

Archive your used AI prompts and back up your Obsidian vault to your own **private** GitHub repo, with two clean buttons. Free. Works without Claude Pro or any AI subscription. Windows.

### 1. Install (once per computer)
- **Python**: python.org → Download. On the first installer screen tick **"Add python.exe to PATH"**.
- **Git**: git-scm.com → Download for Windows → Next through everything.
- Check: open Command Prompt, type `py --version` and `git --version`. Both should print a version.

### 2. Make your GitHub repo
1. Sign up or sign in at github.com.
2. Click **+** (top right) → **New repository**.
3. Name it (e.g. `my-vault`), choose **Private**, and **don't** tick README, .gitignore or license.
4. Click **Create repository** and copy the URL that ends in `.git`.

### 3. Put the kit in your vault
1. From the unzipped folder, copy the `Tools` folder and the `.gitignore` file into your vault's main folder (where `.obsidian` is). If you already have a `.gitignore`, add these lines to yours instead.
   (`.gitignore` is hidden by default: in File Explorer, View → Show → Hidden items.)
2. Open `Tools/github_repo.txt` and paste your repo URL on a new line under the `#` lines. Save.

### 4. First backup
1. Double-click `Tools/Back up to GitHub.bat`.
2. Click **Back up now**. A GitHub sign-in window opens once; sign in there.
3. Refresh your repo page on GitHub. Your notes are there.

From now on: open `Back up to GitHub.bat` → **Back up now** whenever you want. To archive prompts, open `Archive prompts.bat`. Details: `Tools/How to use Tools.md`.

### Keep it private
Your repo is private, so only you (and people you invite under Settings → Collaborators) can see it. Never put passwords or API keys in notes. The backup stops if it finds one, but don't count on that alone.
