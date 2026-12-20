#!/usr/bin/env python3
"""
Now Updater for abnerz.com

Opens a small control panel in your browser where you can:
  - switch the current project shown in "Now building"
  - set its status, current stage and a short update note
  - change its photo
and then save + commit + push to GitHub in one click.

Run it from anywhere:
    python3 tools/now-updater/now_updater.py
or double-click "Update Now.command" in the same folder.

Only uses the Python standard library. Runs on http://127.0.0.1 so only
this Mac can reach it. Pushing uses your existing git login.
"""

import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

PORT = 8765
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DATA_FILE = os.path.join(REPO, "assets", "data", "now.json")
IMG_DIR_REL = "assets/images/now"
IMG_DIR = os.path.join(REPO, *IMG_DIR_REL.split("/"))
MAX_UPLOAD = 25 * 1024 * 1024  # 25 MB
IMAGE_TYPES = {".jpg": ".jpg", ".jpeg": ".jpg", ".png": ".png", ".webp": ".webp", ".heic": ".heic"}
ALLOWED_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}


# ---------------------------------------------------------------- data

def load_data():
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_data(data):
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, DATA_FILE)


def clean_text(value, limit):
    value = str(value or "").replace("\r", "").strip()
    return value[:limit]


def apply_update(data, body):
    """Validate the form and copy it into the data. Returns (data, summary)."""
    projects = data.get("projects", {})
    current = body.get("current")
    if current not in projects:
        raise ValueError("Unknown project.")

    p = projects[current]
    stages = p.get("stages") or []
    try:
        stage = int(body.get("stage", 0))
    except (TypeError, ValueError):
        stage = 0
    if stages:
        stage = max(0, min(stage, len(stages) - 1))
    else:
        stage = 0

    image = body.get("image", p.get("image", ""))
    if image and not re.fullmatch(r"assets/images/now/[\w.-]+", image):
        raise ValueError("Image path looks wrong.")
    if image and not os.path.isfile(os.path.join(REPO, *image.split("/"))):
        raise ValueError("That image file is missing. Choose it again.")

    p["status"] = clean_text(body.get("status"), 40) or "In progress"
    p["note"] = clean_text(body.get("note"), 400)
    p["stage"] = stage
    p["image"] = image
    data["current"] = current
    data["updated"] = datetime.date.today().isoformat()

    stage_name = stages[stage] if stages else ""
    summary = f"{p.get('title', current)}: {p['status']}"
    if stage_name:
        summary += f" ({stage_name})"
    return data, summary


# ---------------------------------------------------------------- images

def save_image(raw, filename, project_key):
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in IMAGE_TYPES:
        raise ValueError("Use a JPG, PNG, WebP or HEIC photo.")
    os.makedirs(IMG_DIR, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", project_key.lower()).strip("-") or "project"
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(IMG_DIR, f"{slug}-{stamp}{IMAGE_TYPES[ext]}")
    with open(path, "wb") as f:
        f.write(raw)

    # On a Mac, use the built-in "sips" tool to convert HEIC to JPEG
    # and shrink big photos so the website stays fast.
    if shutil.which("sips"):
        if path.endswith(".heic"):
            jpg = path[:-5] + ".jpg"
            subprocess.run(["sips", "-s", "format", "jpeg", path, "--out", jpg],
                           capture_output=True, check=False)
            if os.path.isfile(jpg):
                os.remove(path)
                path = jpg
        subprocess.run(["sips", "-Z", "1400", path], capture_output=True, check=False)
        if path.endswith(".jpg"):
            subprocess.run(["sips", "-s", "formatOptions", "80", path],
                           capture_output=True, check=False)
    elif path.endswith(".heic"):
        os.remove(path)
        raise ValueError("HEIC photos can only be converted on a Mac. Use a JPG or PNG.")

    return IMG_DIR_REL + "/" + os.path.basename(path), os.path.getsize(path)


# ---------------------------------------------------------------- git

def git(*args):
    r = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()
    return r.returncode, out


def publish(message):
    log = []
    paths = ["assets/data/now.json"]
    if os.path.isdir(IMG_DIR):
        paths.append(IMG_DIR_REL)

    code, out = git("add", "--", *paths)
    log.append("$ git add " + " ".join(paths) + ("\n" + out if out else ""))
    if code:
        return False, "\n".join(log)

    code, out = git("diff", "--cached", "--quiet", "--", *paths)
    if code == 0:
        log.append("Nothing changed, so there was nothing to push.")
        return True, "\n".join(log)

    code, out = git("commit", "-m", "Now: " + message, "--", *paths)
    log.append("$ git commit\n" + out)
    if code:
        return False, "\n".join(log)

    code, out = git("push")
    log.append("$ git push\n" + out)
    if code:
        # Someone (maybe you, on github.com) pushed first: catch up and retry once.
        code2, out2 = git("pull", "--rebase", "--autostash")
        log.append("$ git pull --rebase\n" + out2)
        if code2 == 0:
            code, out = git("push")
            log.append("$ git push\n" + out)
    if code:
        log.append("\nThe change is saved and committed on this Mac, but the push failed. "
                   "Open GitHub Desktop and press Push origin, or fix the error above.")
        return False, "\n".join(log)

    log.append("\nPushed. abnerz.com updates in about a minute.")
    return True, "\n".join(log)


# ---------------------------------------------------------------- web UI

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Now Updater</title>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;600;800&display=swap" rel="stylesheet">
<style>
:root{--panel:#f2f6fa;--ink:#14202e;--muted:#566577;--line:#dfe6ee;--blue:#1f6fd1;--sky:#7cbcff;--accent:#ff6600}
*{box-sizing:border-box;margin:0;padding:0}
body{font:16px/1.55 Archivo,system-ui,sans-serif;color:var(--ink);background:var(--panel)}
header{background:linear-gradient(180deg,var(--blue),var(--sky));color:#fff;padding:28px 20px 24px}
header div,main{max-width:760px;margin:0 auto}
h1{font-size:28px;font-weight:800;line-height:1.1}
header p{color:#eaf4ff;margin-top:4px}
main{padding:24px 20px 60px;display:grid;gap:16px}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:20px}
.card h2{font-size:17px;font-weight:600;margin-bottom:12px}
label{display:block;font-size:14px;color:var(--muted);margin:12px 0 4px}
select,input[type=text],textarea{width:100%;font:inherit;font-size:16px;padding:10px 12px;border:1px solid var(--line);border-radius:8px;background:#fff;color:var(--ink);min-height:44px}
textarea{min-height:90px;resize:vertical}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}
.chips button{font:inherit;font-size:14px;border:1px solid var(--line);background:#fff;border-radius:999px;padding:6px 14px;min-height:36px;cursor:pointer}
.chips button:hover{border-color:var(--accent)}
.img-row{display:grid;grid-template-columns:200px minmax(0,1fr);gap:16px;align-items:start}
.preview{width:200px;aspect-ratio:4/3;border-radius:10px;background:var(--panel);border:1px dashed var(--line);object-fit:cover;display:block}
.noimg{display:grid;place-items:center;color:var(--muted);font-size:14px}
.btn{font:inherit;font-weight:600;border:0;border-radius:8px;padding:12px 22px;min-height:44px;cursor:pointer;background:var(--accent);color:#fff}
.btn:hover{background:#e65a00}
.btn:disabled{opacity:.6;cursor:wait}
.ghost{font:inherit;font-weight:600;background:none;border:1px solid var(--line);border-radius:8px;padding:10px 16px;min-height:44px;cursor:pointer;color:var(--ink)}
.row{display:flex;gap:12px;flex-wrap:wrap;align-items:center;margin-top:12px}
pre{background:#14202e;color:#e8eef5;border-radius:8px;padding:14px;font-size:13px;white-space:pre-wrap;overflow-wrap:anywhere;margin-top:12px}
.small{font-size:14px;color:var(--muted)}
.ok{color:#137a3a}.err{color:#b3261e}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
@media(max-width:560px){.img-row{grid-template-columns:1fr}.preview{width:100%}}
</style>
</head>
<body>
<header><div><h1>Now Updater</h1><p>Update the "Now building" card on abnerz.com and push it to GitHub.</p></div></header>
<main>
  <section class="card">
    <h2>Current project</h2>
    <label for="project">Show this project on the website</label>
    <select id="project"></select>
  </section>

  <section class="card">
    <h2>Status</h2>
    <label for="stage">Current stage</label>
    <select id="stage"></select>
    <label for="status">Status label</label>
    <input type="text" id="status" maxlength="40">
    <div class="chips" id="chips"></div>
    <label for="note">Latest update (optional, shown on the site)</label>
    <textarea id="note" maxlength="400" placeholder="Got the 500 Hz loop running on the scope."></textarea>
  </section>

  <section class="card">
    <h2>Photo</h2>
    <div class="img-row">
      <div id="previewWrap"></div>
      <div>
        <p class="small">JPG, PNG, WebP or HEIC. Big photos are shrunk automatically.</p>
        <div class="row">
          <label class="ghost" for="file" style="margin:0">Choose photo</label>
          <input type="file" id="file" accept=".jpg,.jpeg,.png,.webp,.heic,image/*" hidden>
          <button type="button" class="ghost" id="removeImg">Remove photo</button>
        </div>
        <p class="small" id="imgMsg" style="margin-top:8px"></p>
      </div>
    </div>
  </section>

  <section class="card">
    <h2>Publish</h2>
    <p class="small">Saves the change, commits it and pushes to GitHub. The site updates about a minute later.</p>
    <div class="row">
      <button type="button" class="btn" id="publish">Save and push</button>
      <span id="pubMsg" class="small"></span>
    </div>
    <pre id="log" hidden></pre>
  </section>
</main>
<script>
{
const $ = id => document.getElementById(id);
let data = null;
let image = "";
const STATUSES = ["In progress", "Testing", "Building", "Debugging", "Paused", "Done"];

$("chips").innerHTML = "";
STATUSES.forEach(s => {
  const b = document.createElement("button");
  b.type = "button"; b.textContent = s;
  b.addEventListener("click", () => { $("status").value = s; });
  $("chips").append(b);
});

function showPreview() {
  const wrap = $("previewWrap");
  wrap.textContent = "";
  if (image) {
    const img = document.createElement("img");
    img.className = "preview";
    img.src = "/file?path=" + encodeURIComponent(image) + "&t=" + Date.now();
    img.alt = "Project photo";
    wrap.append(img);
  } else {
    const d = document.createElement("div");
    d.className = "preview noimg";
    d.textContent = "No photo";
    wrap.append(d);
  }
  $("removeImg").hidden = !image;
}

function fillProject() {
  const key = $("project").value;
  const p = data.projects[key];
  $("stage").textContent = "";
  const stages = p.stages || [];
  stages.forEach((name, i) => {
    const o = document.createElement("option");
    o.value = i; o.textContent = (i + 1) + ". " + name;
    $("stage").append(o);
  });
  $("stage").disabled = stages.length === 0;
  $("stage").value = String(p.stage || 0);
  $("status").value = p.status || "In progress";
  $("note").value = p.note || "";
  image = p.image || "";
  showPreview();
  $("imgMsg").textContent = "";
}

async function load() {
  const r = await fetch("/api/data");
  data = await r.json();
  $("project").textContent = "";
  Object.keys(data.projects).forEach(key => {
    const o = document.createElement("option");
    o.value = key; o.textContent = data.projects[key].title || key;
    $("project").append(o);
  });
  $("project").value = data.current;
  fillProject();
}

$("project").addEventListener("change", fillProject);

$("file").addEventListener("change", async () => {
  const f = $("file").files[0];
  if (!f) return;
  $("imgMsg").textContent = "Uploading " + f.name + "…";
  try {
    const r = await fetch("/api/image?project=" + encodeURIComponent($("project").value), {
      method: "POST",
      headers: { "X-Filename": encodeURIComponent(f.name) },
      body: f
    });
    const j = await r.json();
    if (!r.ok) throw new Error(j.error || "Upload failed");
    image = j.path;
    showPreview();
    $("imgMsg").textContent = "Ready (" + Math.round(j.bytes / 1024) + " KB). Press Save and push to publish it.";
  } catch (e) {
    $("imgMsg").textContent = e.message;
  }
  $("file").value = "";
});

$("removeImg").addEventListener("click", () => {
  image = ""; showPreview();
  $("imgMsg").textContent = "Photo removed. Press Save and push to publish.";
});

$("publish").addEventListener("click", async () => {
  const btn = $("publish");
  btn.disabled = true;
  $("pubMsg").className = "small";
  $("pubMsg").textContent = "Pushing…";
  $("log").hidden = true;
  try {
    const r = await fetch("/api/publish", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        current: $("project").value,
        stage: Number($("stage").value || 0),
        status: $("status").value,
        note: $("note").value,
        image: image
      })
    });
    const j = await r.json();
    $("log").textContent = j.log || j.error || "";
    $("log").hidden = !$("log").textContent;
    $("pubMsg").className = j.ok ? "small ok" : "small err";
    $("pubMsg").textContent = j.ok ? "Done." : (j.error || "Something went wrong. See the log.");
    if (j.ok) await load();
  } catch (e) {
    $("pubMsg").className = "small err";
    $("pubMsg").textContent = "Couldn't reach the updater. Is it still running?";
  }
  btn.disabled = false;
});

load().catch(() => { $("pubMsg").textContent = "Couldn't load now.json."; });
}
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "NowUpdater"

    def log_message(self, fmt, *args):
        pass  # keep the terminal quiet

    def _host_ok(self):
        return self.headers.get("Host", "") in ALLOWED_HOSTS

    def _origin_ok(self):
        origin = self.headers.get("Origin")
        return origin is None or origin in {f"http://{h}" for h in ALLOWED_HOSTS}

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "Forbidden"})
        url = urlparse(self.path)
        if url.path == "/":
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if url.path == "/api/data":
            try:
                return self._send(200, load_data())
            except Exception as e:
                return self._send(500, {"error": f"Couldn't read now.json: {e}"})
        if url.path == "/file":
            rel = parse_qs(url.query).get("path", [""])[0]
            if not re.fullmatch(r"assets/images/now/[\w.-]+", rel):
                return self._send(404, {"error": "Not found"})
            full = os.path.join(REPO, *rel.split("/"))
            if not os.path.isfile(full):
                return self._send(404, {"error": "Not found"})
            ext = os.path.splitext(full)[1].lower()
            ctype = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}.get(ext, "application/octet-stream")
            with open(full, "rb") as f:
                return self._send(200, f.read(), ctype)
        return self._send(404, {"error": "Not found"})

    def do_POST(self):
        if not (self._host_ok() and self._origin_ok()):
            return self._send(403, {"error": "Forbidden"})
        url = urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_UPLOAD:
            return self._send(413, {"error": "That file is too big (25 MB max)."})
        raw = self.rfile.read(length) if length else b""

        if url.path == "/api/image":
            try:
                data = load_data()
                key = parse_qs(url.query).get("project", [""])[0]
                if key not in data.get("projects", {}):
                    raise ValueError("Unknown project.")
                name = parse_qs("f=" + self.headers.get("X-Filename", "")).get("f", [""])[0]
                if not raw:
                    raise ValueError("The file was empty.")
                path, size = save_image(raw, name, key)
                return self._send(200, {"path": path, "bytes": size})
            except ValueError as e:
                return self._send(400, {"error": str(e)})
            except Exception as e:
                return self._send(500, {"error": f"Couldn't save the photo: {e}"})

        if url.path == "/api/publish":
            with publish_lock:
                try:
                    body = json.loads(raw or b"{}")
                    data, summary = apply_update(load_data(), body)
                    save_data(data)
                except ValueError as e:
                    return self._send(400, {"ok": False, "error": str(e)})
                except Exception as e:
                    return self._send(500, {"ok": False, "error": f"Couldn't save: {e}"})
                ok, log = publish(summary)
                return self._send(200, {"ok": ok, "log": log,
                                        "error": None if ok else "Saved, but the push didn't finish."})

        return self._send(404, {"error": "Not found"})


publish_lock = threading.Lock()


def main():
    if not os.path.isfile(DATA_FILE):
        sys.exit(f"Couldn't find {DATA_FILE}. Run this from inside the AbnerZ repo.")
    if not shutil.which("git"):
        sys.exit("git isn't installed. Install the Xcode command line tools: xcode-select --install")
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        url = f"http://127.0.0.1:{PORT}/"
        print(f"The updater already seems to be running. Opening {url}")
        webbrowser.open(url)
        return
    url = f"http://127.0.0.1:{PORT}/"
    print(f"Now Updater running at {url}")
    print("Leave this window open while you use it. Press Ctrl+C to stop.")
    threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
