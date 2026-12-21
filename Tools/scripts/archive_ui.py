"""Browser page for archiving used prompts (Tim, 2026-12-21).

Starts a tiny web server on THIS computer only (127.0.0.1), opens the page in your
browser and uses archive_used_prompts.py for the real work. Same rules: it only moves
notes whose first line starts with "Used:", never deletes, skips Archive/.

Run: double-click Tools/Archive prompts.bat  (or py Tools/scripts/archive_ui.py)
Stop: click "Quit" on the page, or close this window.
Python 3.8+, standard library only.
"""
import json
import secrets
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.dont_write_bytecode = True  # no __pycache__ folder in the vault
sys.path.insert(0, str(Path(__file__).resolve().parent))  # find archive_used_prompts.py next to this file
import archive_used_prompts as core  # noqa: E402

TOKEN = secrets.token_urlsafe(16)  # random per run, so other pages can't call the server
OWNERS = ("Claude", "Codex", "Unsorted")


def state():
    moves, stubs = core.scan()
    log = core.ARCHIVE / "archive-log.md"
    recent = []
    if log.exists():
        recent = [l[2:] for l in log.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("- ")][-8:]
    return {
        "vault": core.VAULT.name,
        "time": core.now_manila(),
        "prompts": [{"path": str(p.relative_to(core.VAULT)).replace("\\", "/"), "owner": who} for p, who in moves],
        "stubs": [str(s.relative_to(core.VAULT)).replace("\\", "/") for s in stubs],
        "recent": recent[::-1],
    }


def archive(items):
    # only files the scan finds right now may move, and only to a known folder
    allowed = {str(p.relative_to(core.VAULT)).replace("\\", "/"): p for p, _ in core.scan()[0]}
    now, log, done, skipped = core.now_manila(), [], [], []
    for it in items:
        rel, who = it.get("path"), it.get("owner")
        if rel in allowed and who in OWNERS:
            dest, line = core.move_one(allowed[rel], who, now)
            log.append(line)
            done.append(rel)
        else:
            skipped.append(rel)
    if log:
        core.write_log(log)
    return {"moved": done, "skipped": skipped}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet console
        pass

    def send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def authed(self):
        q = parse_qs(urlparse(self.path).query)
        return q.get("t", [""])[0] == TOKEN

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
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self.send(400, "{}")
        if route == "/api/archive":
            return self.send(200, json.dumps(archive(body.get("items", []))))
        if route == "/api/quit":
            self.send(200, "{}")
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        self.send(404, "{}")


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Prompt archive</title>
<style>
:root{--bg:#161618;--card:#1f1f23;--line:#2e2e34;--text:#e8e8ea;--mute:#9a9aa3;--acc:#8b7cf6;--ok:#4cc38a;--warn:#e5a54b}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,Segoe UI,sans-serif}
main{max-width:860px;margin:0 auto;padding:28px 20px 60px}
header{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;margin-bottom:20px}
h1{margin:0;font-size:22px} .sub{color:var(--mute);font-size:13px;margin-top:2px}
h2{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--mute);margin:26px 0 8px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:6px 0}
.row{display:flex;align-items:center;gap:12px;padding:10px 16px;border-top:1px solid var(--line)}
.row:first-child{border-top:0}
.name{flex:1;min-width:0;overflow-wrap:anywhere}
.name b{font-weight:600} .name small{display:block;color:var(--mute);font-size:12px}
select,button{font:inherit;color:var(--text);background:#2a2a30;border:1px solid var(--line);border-radius:8px;padding:6px 10px}
button{cursor:pointer} button:hover{border-color:var(--acc)}
button.primary{background:var(--acc);border-color:var(--acc);color:#fff;font-weight:600;padding:9px 18px}
button.primary:disabled{opacity:.4;cursor:default}
input[type=checkbox]{width:18px;height:18px;accent-color:var(--acc)}
.empty{padding:22px 16px;color:var(--mute);text-align:center}
.bar{display:flex;gap:10px;align-items:center;margin-top:12px}
.tag{font-size:12px;border-radius:999px;padding:2px 9px;border:1px solid var(--line);color:var(--mute)}
.tag.Claude{color:#b9a8ff;border-color:#5a4fb0}.tag.Codex{color:#7fd6b2;border-color:#2f7a5d}.tag.Unsorted{color:var(--warn);border-color:#8a6422}
#msg{margin-top:14px;min-height:22px;color:var(--ok)}
.note{color:var(--mute);font-size:13px;margin-top:8px}
</style></head><body><main>
<header><div><h1>Prompt archive</h1><div class="sub" id="sub">loading…</div></div>
<button id="quit">Quit</button></header>

<h2>Used prompts waiting</h2>
<div class="card" id="list"></div>
<div class="bar"><button class="primary" id="go" disabled>Archive selected</button>
<label class="sub"><input type="checkbox" id="all" checked> select all</label></div>
<div id="msg"></div>
<div class="note">Moves files into <code>Archive/Master Prompts/</code>. Nothing is deleted. Only notes with <code>Used:</code> on the first line show up here.</div>

<h2>Leftover pointer files</h2>
<div class="card" id="stubs"></div>
<div class="note">These point to an archived copy. Delete them yourself in Obsidian when you like.</div>

<h2>Recently archived</h2>
<div class="card" id="recent"></div>
</main>
<script>
const T="__TOKEN__", $=id=>document.getElementById(id);
const api=(p,o)=>fetch(p+"?t="+T,o).then(r=>r.json());
let data=null;
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
function fill(box,items,build,emptyText){box.replaceChildren();
  if(!items.length){box.append(el("div","empty",emptyText));return}
  items.forEach(i=>box.append(build(i)))}
function render(){
  $("sub").textContent=data.vault+" · Manila time "+data.time;
  fill($("list"),data.prompts,p=>{
    const r=el("div","row"),c=el("input");c.type="checkbox";c.checked=$("all").checked;c.dataset.path=p.path;
    const n=el("div","name"),parts=p.path.split("/"),file=parts.pop();
    const b=el("b",null,file);n.append(b,el("small",null,parts.join("/")||"vault root"));
    const s=el("select");s.dataset.path=p.path;["Claude","Codex","Unsorted"].forEach(o=>{const op=el("option",null,o);if(o===p.owner)op.selected=true;s.append(op)});
    r.append(c,n,s);return r},"Nothing to archive. Mark a prompt with “Used:” on its first line.");
  fill($("stubs"),data.stubs,s=>{const r=el("div","row");r.append(el("div","name",s));return r},"None.");
  fill($("recent"),data.recent,l=>{const r=el("div","row");r.append(el("div","name",l));return r},"Nothing archived yet.");
  upd()}
function upd(){$("go").disabled=!document.querySelector("#list input[type=checkbox]:checked")}
async function load(){data=await api("/api/state");render()}
$("all").onchange=()=>{document.querySelectorAll("#list input[type=checkbox]").forEach(c=>c.checked=$("all").checked);upd()};
$("list").onchange=upd;
$("go").onclick=async()=>{
  const items=[...document.querySelectorAll("#list input[type=checkbox]:checked")].map(c=>({path:c.dataset.path,owner:document.querySelector('#list select[data-path="'+CSS.escape(c.dataset.path)+'"]').value}));
  $("go").disabled=true;
  const r=await api("/api/archive",{method:"POST",body:JSON.stringify({items})});
  $("msg").textContent="Moved "+r.moved.length+" file(s)."+(r.skipped.length?" Skipped "+r.skipped.length+" (changed since the page loaded).":"");
  await load()};
$("quit").onclick=async()=>{await api("/api/quit",{method:"POST",body:"{}"});document.body.innerHTML="<main><h1>Closed.</h1><p class='sub'>You can close this tab.</p></main>"};
load();
</script></body></html>
"""


def main():
    server = HTTPServer(("127.0.0.1", 0), Handler)  # port picked by Windows, local only
    url = f"http://127.0.0.1:{server.server_port}/?t={TOKEN}"
    print(f"Vault: {core.VAULT}\nPage: {url}\nClick Quit on the page (or close this window) to stop.")
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
