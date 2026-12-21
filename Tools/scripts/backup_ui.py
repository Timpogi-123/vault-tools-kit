"""Browser page for the GitHub backup (Tim, 2026-12-21). Same file in every vault.

Shows how many backups this vault has, when the last one ran, what is waiting,
whether the 2-hour schedule and the session-end hook are on, and the backup history.
"Back up now" runs github_backup.py (same safety check: stops on keys, passwords
or files over 95 MB). Server runs on THIS computer only (127.0.0.1).

Run: double-click Tools/Back up to GitHub.bat  (or py Tools/scripts/backup_ui.py)
Stop: click "Quit" on the page, or close the window.
Python 3.8+, standard library only. Needs Git for the numbers.
"""
import json
import re
import secrets
import shutil
import subprocess
import sys
import threading
import webbrowser
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

SCRIPTS = Path(__file__).resolve().parent
TOOLS = SCRIPTS.parent
VAULT = TOOLS.parent
TOKEN = secrets.token_urlsafe(16)
RUN = {"busy": False, "output": "", "ok": None}
LOCK = threading.Lock()
MSG = re.compile(r"^Backup (\d{4}-\d\d-\d\d \d\d:\d\d)(?: \((manual|auto|page)\))?$")


def git(*args):
    if not shutil.which("git"):
        return None
    try:
        r = subprocess.run(["git", *args], cwd=VAULT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def now_manila():
    return datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")


def cfg_lines():
    f = TOOLS / "github_repo.txt"
    if not f.exists():
        return []
    return [l.strip() for l in f.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip() and not l.startswith("#")]


def owner():
    for l in cfg_lines():
        m = re.match(r"^owner\s*:\s*(\S+)", l, re.I)
        if m:
            return m.group(1)
    return ""


def classmates(base):
    """Classmates' branches on GitHub (as of the last check) and how many backups each has that main doesn't."""
    out = git("for-each-ref", "--sort=-committerdate", "--format=%(refname:short)|%(committerdate:format:%Y-%m-%d %H:%M)",
              "refs/remotes/origin/work/") or ""
    rows = []
    for line in out.splitlines():
        ref, date = (line.split("|", 1) + [""])[:2]
        n = git("rev-list", "--count", f"origin/main..{ref}")
        ahead = int(n.strip()) if n and n.strip().isdigit() else 0
        name = ref.split("work/", 1)[-1]
        rows.append({"who": name, "branch": "work/" + name, "date": date, "ahead": ahead,
                     "link": f"{base}/compare/main...work/{name}" if base else ""})
    return rows


def repo_url():
    f = TOOLS / "github_repo.txt"
    if f.exists():
        for l in cfg_lines():
            if not re.match(r"^owner\s*:", l, re.I):
                return l
    return ""


def schedule_on():
    if not shutil.which("schtasks"):
        return None
    try:
        r = subprocess.run(["schtasks", "/query", "/tn", f"Vault backup - {VAULT.name}"],
                           capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.returncode == 0


def hook_on():
    f = VAULT / ".claude" / "settings.json"
    try:
        return f.exists() and "github_backup.py" in f.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def history():
    out = git("log", "-n", "200", "--date=format:%Y-%m-%d %H:%M", "--pretty=format:@@%h|%ad|%s", "--shortstat")
    items = []
    for block in (out or "").split("@@")[1:]:
        lines = [l for l in block.strip().splitlines() if l.strip()]
        h, date, subject = (lines[0].split("|", 2) + ["", ""])[:3]
        m = MSG.match(subject)
        files = re.search(r"(\d+) files? changed", " ".join(lines[1:]))
        items.append({"hash": h, "date": date, "subject": subject, "backup": bool(m),
                      "source": (m.group(2) or "manual") if m else "other",
                      "files": int(files.group(1)) if files else 0})
    return items


def state():
    has_git = shutil.which("git") is not None
    is_repo = (VAULT / ".git").exists()
    hist = history() if is_repo else []
    backups = [h for h in hist if h["backup"]]
    waiting = None
    if is_repo and git("rev-parse", "--abbrev-ref", "@{u}") is not None:
        n = git("rev-list", "--count", "@{u}..HEAD")
        waiting = int(n.strip()) if n and n.strip().isdigit() else None
    status = git("status", "--porcelain") if is_repo else None
    log = TOOLS / "backup.log"
    recent_log = log.read_text(encoding="utf-8", errors="replace").splitlines()[-12:][::-1] if log.exists() else []
    result = next((l for l in recent_log if re.search(r"Done:|No changes|STOPPED|failed|Not set up", l)), "")
    stopped = "" if re.search(r"Done:|No changes", result) else result  # only if the NEWEST run had a problem
    url = repo_url()
    web = re.sub(r"\.git$", "", url) if url.startswith("https://") else ""
    own = owner()
    me = (git("config", "--local", "vault.user") or "").strip() if is_repo else ""
    if not own:
        mode = "solo"
    elif not me:
        mode = "needs_user" if is_repo else "owner_setup"
    else:
        mode = "owner" if me.lower() == own.lower() else "member"
    branch = (git("branch", "--show-current") or "").strip() if is_repo else ""
    with LOCK:
        run = dict(RUN)
    return {
        "owner": own, "me": me, "mode": mode, "branch": branch,
        "classmates": classmates(web) if mode == "owner" else [],
        "vault": VAULT.name, "time": now_manila(), "git": has_git, "repo": is_repo,
        "url": web or url, "pushed": waiting is not None,
        "total": len(backups),
        "today": sum(1 for b in backups if b["date"].startswith(now_manila()[:10])),
        "last": backups[0]["date"] if backups else "",
        "waiting": waiting, "changes": len([l for l in (status or "").splitlines() if l.strip()]),
        "schedule": schedule_on(), "hook": hook_on(),
        "history": hist[:40], "log": recent_log, "stopped": stopped, "run": run,
    }


def save_user(name):
    if not (VAULT / ".git").exists() or not re.match(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$", name or ""):
        return False
    return git("config", "--local", "vault.user", name) is not None


def run_backup(extra=()):
    with LOCK:
        if RUN["busy"]:
            return False
        RUN.update(busy=True, output="", ok=None)

    def work():
        try:
            r = subprocess.run([sys.executable, str(SCRIPTS / "github_backup.py"), "--ui", *extra], cwd=VAULT,
                               capture_output=True, text=True, encoding="utf-8", errors="replace",
                               stdin=subprocess.DEVNULL, timeout=600)
            out, ok = (r.stdout + r.stderr).strip(), r.returncode == 0
        except subprocess.TimeoutExpired:
            out, ok = "The backup took over 10 minutes and was stopped.", False
        with LOCK:
            RUN.update(busy=False, output=out, ok=ok)

    threading.Thread(target=work, daemon=True).start()
    return True


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def authed(self):
        return parse_qs(urlparse(self.path).query).get("t", [""])[0] == TOKEN

    def do_GET(self):
        route = urlparse(self.path).path
        if not self.authed():
            return self.send(403, "Open the page from the link the script printed.", "text/plain")
        if route == "/":
            return self.send(200, PAGE.replace("__TOKEN__", TOKEN), "text/html")
        if route == "/api/state":
            return self.send(200, json.dumps(state()))
        self.send(404, "not found", "text/plain")

    def do_POST(self):
        route = urlparse(self.path).path
        if not self.authed():
            return self.send(403, "{}")
        if route == "/api/backup":
            return self.send(200, json.dumps({"started": run_backup()}))
        if route == "/api/update":
            return self.send(200, json.dumps({"started": run_backup(("--update",))}))
        if route == "/api/user":
            n = int(self.headers.get("Content-Length") or 0)
            try:
                name = json.loads(self.rfile.read(n) or b"{}").get("user", "").strip()
            except (ValueError, AttributeError):
                return self.send(400, "{}")
            return self.send(200, json.dumps({"ok": save_user(name)}))
        if route == "/api/quit":
            self.send(200, "{}")
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        self.send(404, "{}")


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vault backup</title>
<style>
:root{--bg:#141416;--card:#1c1c20;--line:#2b2b31;--text:#ececef;--mute:#9696a0;--acc:#8b7cf6;--ok:#4cc38a;--warn:#e5a54b;--bad:#ef6b6b}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,"Segoe UI",sans-serif}
main{max-width:920px;margin:0 auto;padding:30px 20px 60px}
header{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:22px}
h1{margin:0;font-size:22px;letter-spacing:-.01em}.sub{color:var(--mute);font-size:13px;margin-top:2px}
.sub a{color:var(--mute)}
h2{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--mute);margin:28px 0 10px;font-weight:600}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
@media(max-width:700px){.tiles{grid-template-columns:repeat(2,1fr)}}
.tile{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.tile .k{font-size:12px;color:var(--mute)}.tile .v{font-size:26px;font-weight:650;margin-top:4px;font-variant-numeric:tabular-nums}
.tile .s{font-size:12px;color:var(--mute);margin-top:2px}
.tile .v.small{font-size:17px;padding-top:7px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px}
.row{display:flex;align-items:center;gap:12px;padding:11px 16px;border-top:1px solid var(--line)}
.row:first-child{border-top:0}
.grow{flex:1;min-width:0;overflow-wrap:anywhere}.mono{font:12.5px ui-monospace,Consolas,monospace;color:var(--mute)}
.pills{display:flex;flex-wrap:wrap;gap:8px}
.pill{display:flex;align-items:center;gap:8px;background:var(--card);border:1px solid var(--line);border-radius:999px;padding:6px 14px;font-size:13px}
.dot{width:8px;height:8px;border-radius:50%;background:var(--mute)}.dot.on{background:var(--ok)}.dot.off{background:var(--warn)}
.tag{font-size:11.5px;border-radius:999px;padding:1px 9px;border:1px solid var(--line);color:var(--mute);white-space:nowrap}
.tag.auto{color:#7fd6b2;border-color:#2f7a5d}.tag.manual{color:#b9a8ff;border-color:#5a4fb0}.tag.page{color:#8fc7ff;border-color:#2f5f8a}
button{font:inherit;color:var(--text);background:#26262c;border:1px solid var(--line);border-radius:8px;padding:7px 14px;cursor:pointer}
button:hover{border-color:var(--acc)}
button.primary{background:var(--acc);border-color:var(--acc);color:#fff;font-weight:600;padding:10px 20px}
button:disabled{opacity:.45;cursor:default}
.bar{display:flex;gap:12px;align-items:center;margin-top:16px;flex-wrap:wrap}
.alert{border-radius:12px;padding:12px 16px;margin-top:14px;font-size:14px;border:1px solid}
.alert.warn{background:#2a2216;border-color:#6b4f22;color:#f1c98a}.alert.bad{background:#2b1818;border-color:#7a3030;color:#f3a7a7}.alert.ok{background:#16261e;border-color:#2f6b4c;color:#9be3bf}
pre{white-space:pre-wrap;margin:8px 0 0;font:12.5px ui-monospace,Consolas,monospace}
.empty{padding:22px 16px;color:var(--mute);text-align:center}
.note{color:var(--mute);font-size:13px;margin-top:8px}
#setup .alert{margin:0 0 14px}
.field{display:flex;gap:8px;margin-top:10px}.field input{flex:1;font:inherit;color:var(--text);background:#141416;border:1px solid var(--line);border-radius:8px;padding:8px 10px}
.branch{font:12.5px ui-monospace,Consolas,monospace;background:#26262c;border:1px solid var(--line);border-radius:6px;padding:1px 7px}
a.btn{color:var(--text);text-decoration:none;border:1px solid var(--line);border-radius:8px;padding:5px 12px;font-size:13px;white-space:nowrap}a.btn:hover{border-color:var(--acc)}
.spin{width:14px;height:14px;border:2px solid #fff6;border-top-color:#fff;border-radius:50%;animation:s 0.8s linear infinite;display:inline-block;vertical-align:-2px;margin-right:8px}
@keyframes s{to{transform:rotate(360deg)}}
</style></head><body><main>
<header><div><h1>Vault backup</h1><div class="sub" id="sub">loading…</div></div><button id="quit">Quit</button></header>
<div id="setup"></div>
<div class="tiles">
 <div class="tile"><div class="k">Total backups</div><div class="v" id="total">–</div><div class="s" id="today"></div></div>
 <div class="tile"><div class="k">Last backup</div><div class="v small" id="last">–</div><div class="s">Manila time</div></div>
 <div class="tile"><div class="k">Waiting to push</div><div class="v" id="waiting">–</div><div class="s">saved here, not on GitHub</div></div>
 <div class="tile"><div class="k">Changed files</div><div class="v" id="changes">–</div><div class="s">since the last backup</div></div>
</div>
<div class="bar"><button class="primary" id="go">Back up now</button><span class="sub" id="hint">Checks for keys, passwords and big files first.</span></div>
<div id="result"></div>
<div id="team"></div>
<h2>Automatic backups</h2>
<div class="pills" id="pills"></div>
<h2>History</h2>
<div class="card" id="hist"></div>
<h2>Run log</h2>
<div class="card" id="log"></div>
<div class="note">Nothing here deletes files. Backups follow <code>.gitignore</code>, so .zip files and local settings stay off GitHub.</div>
</main>
<script>
const T="__TOKEN__",$=id=>document.getElementById(id);
const api=(p,o)=>fetch(p+"?t="+T,o).then(r=>r.json());
let wasBusy=false,timer=null;
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
function pill(label,on,offText){const p=el("div","pill"),d=el("span","dot "+(on===true?"on":on===false?"off":""));
  p.append(d,el("span",null,label+": "+(on===true?"on":on===false?offText:"unknown")));return p}
function alert(kind,title,body){const a=el("div","alert "+kind);a.append(el("b",null,title));if(body){const pr=el("pre",null,body);a.append(pr)}return a}
function alert0(m){$("result").replaceChildren(alert("bad",m,""))}
function renderTeam(d){const box=$("team");box.replaceChildren();
  if(d.mode==="member"){const h=el("h2",null,"Your branch");const c=el("div","card"),r=el("div","row"),g=el("div","grow");
    g.append("Backups go to ",el("span","branch",d.branch||("work/"+d.me)),", not main. "+d.owner+" checks and merges them.");
    const b=el("button",null,"Get "+d.owner+"'s latest");b.disabled=d.run.busy;b.onclick=async()=>{$("result").replaceChildren();await api("/api/update",{method:"POST",body:"{}"});wasBusy=true;load()};
    r.append(g,b);c.append(r);box.append(h,c)}
  if(d.mode==="owner"){const h=el("h2",null,"Classmates' work");const c=el("div","card");
    const top=el("div","row"),g=el("div","grow sub","Branches waiting for your review. Merge them on GitHub when they're good.");
    const b=el("button",null,"Check for new work");b.disabled=d.run.busy;b.onclick=async()=>{$("result").replaceChildren();await api("/api/update",{method:"POST",body:"{}"});wasBusy=true;load()};
    top.append(g,b);c.append(top);
    if(!d.classmates.length)c.append(el("div","empty","No classmate branches yet."));
    d.classmates.forEach(m=>{const r=el("div","row");r.append(el("span","branch",m.branch));
      r.append(el("div","grow",m.ahead?m.ahead+" new backup"+(m.ahead===1?"":"s"):"nothing new"));r.append(el("span","sub",m.date));
      if(m.link&&m.ahead){const a=el("a","btn","Review");a.href=m.link;a.target="_blank";a.rel="noopener";r.append(a)}c.append(r)});
    box.append(h,c)}}
function render(d){
  const sub=$("sub");sub.replaceChildren(d.vault+" · "+d.time+" Manila");
  if(d.url){sub.append(" · ");const a=el("a",null,d.url.replace(/^https:\/\//,""));a.href=d.url;a.target="_blank";a.rel="noopener";sub.append(a)}
  const s=$("setup");s.replaceChildren();
  if(!d.git)s.append(alert("bad","Git was not found.","Install Git for Windows from git-scm.com, then open this page again."));
  else if(!d.repo)s.append(alert("warn","Not set up yet.","Click “Back up now” once. The first push opens a GitHub sign-in window in your browser."));
  else if(!d.pushed)s.append(alert("warn","Not on GitHub yet.","Nothing has been pushed so far. Click “Back up now” and sign in if GitHub asks."));
  if(d.stopped)s.append(alert("bad","The last run had a problem",d.stopped));
  if(d.mode==="needs_user"){const a=alert("warn","Shared vault: who are you?","Type your GitHub username. Your backups go to your own branch, and "+d.owner+" reviews them before they go into main.");
    const f=el("div","field"),i=el("input");i.placeholder="your GitHub username";i.id="uname";const b=el("button",null,"Save");
    b.onclick=async()=>{const r=await api("/api/user",{method:"POST",body:JSON.stringify({user:i.value})});if(!r.ok)alert0("That doesn't look like a GitHub username.");load()};
    f.append(i,b);a.append(f);s.append(a)}
  renderTeam(d);
  $("total").textContent=d.total;$("today").textContent=d.today+" today";
  $("last").textContent=d.last||"never";
  $("waiting").textContent=d.waiting==null?"–":d.waiting;
  $("changes").textContent=d.repo?d.changes:"–";
  $("pills").replaceChildren(pill("Every 2 hours",d.schedule,"off (Tools/scripts/schedule_backup.bat)"),pill("When a Claude Code session ends",d.hook,"off (Tools/scripts/install_session_end_hook.bat)"));
  const h=$("hist");h.replaceChildren();
  if(!d.history.length)h.append(el("div","empty","No backups yet."));
  d.history.forEach(i=>{const r=el("div","row");r.append(el("span","mono",i.hash));
    const g=el("div","grow",i.backup?i.date:i.subject);r.append(g);
    r.append(el("span","sub",i.files+" file"+(i.files===1?"":"s")));
    r.append(el("span","tag "+i.source,i.backup?i.source:"other"));h.append(r)});
  const l=$("log");l.replaceChildren();
  if(!d.log.length)l.append(el("div","empty","No runs yet."));
  d.log.forEach(x=>{const r=el("div","row");r.append(el("div","grow mono",x));l.append(r)});
  const go=$("go");go.disabled=!d.git||d.run.busy||d.mode==="needs_user";
  go.replaceChildren();if(d.run.busy){go.append(el("span","spin"));go.append("Backing up…")}else go.append("Back up now");
  if(wasBusy&&!d.run.busy){$("result").replaceChildren(alert(d.run.ok?"ok":"bad",d.run.ok?"Backup finished":"Backup stopped",d.run.output))}
  wasBusy=d.run.busy;
  clearTimeout(timer);timer=setTimeout(load,d.run.busy?1500:15000)}
async function load(){try{render(await api("/api/state"))}catch(e){$("sub").textContent="Page closed or server stopped."}}
$("go").onclick=async()=>{$("result").replaceChildren();await api("/api/backup",{method:"POST",body:"{}"});wasBusy=true;load()};
$("quit").onclick=async()=>{clearTimeout(timer);await api("/api/quit",{method:"POST",body:"{}"});document.body.innerHTML="<main><h1>Closed.</h1><p class='sub'>You can close this tab.</p></main>"};
load();
</script></body></html>
"""


def main():
    server = HTTPServer(("127.0.0.1", 0), Handler)
    url = f"http://127.0.0.1:{server.server_port}/?t={TOKEN}"
    print(f"Vault: {VAULT}\nPage: {url}\nClick Quit on the page (or close this window) to stop.")
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
