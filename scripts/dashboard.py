#!/usr/bin/env python3
"""Local server for the workspace page: add scripts and push the repo to GitHub.

Run from anywhere:   python3 scripts/dashboard.py          (then open http://127.0.0.1:8765)
Another port:        python3 scripts/dashboard.py --port 9000

It listens on this Mac only. It never runs the scripts you add.
"""
import argparse
import hashlib
import json
import mimetypes
import os
import re
import secrets
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
CUSTOM = SCRIPTS / "custom"
# A new token on every start. Only the page served by this process knows it, so other
# websites open in your browser cannot add files or push.
TOKEN = secrets.token_urlsafe(32)

SCRIPT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}\.(sh|py|js|mjs)")
MAX_SCRIPT_BYTES = 512 * 1024
MAX_PUSH_BYTES = 50 * 1024 * 1024
SECRET_FILE = re.compile(r"(^|/)(\.env(\..+)?|id_rsa|id_ed25519|.+\.(pem|key|p12))$")
SECRET_TEXT = re.compile(
    rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"
    rb"|AKIA[0-9A-Z]{16}"
    rb"|gh[pousr]_[A-Za-z0-9]{36}"
    rb"|github_pat_[A-Za-z0-9_]{60,}"
    rb"|hf_[A-Za-z0-9]{30,}"
    rb"|(?<![A-Za-z0-9])sk-[A-Za-z0-9_-]{32,}"
    rb"|xox[abprs]-[A-Za-z0-9-]{20,}"
)


class Refused(Exception):
    """A request we will not carry out; the message is shown on the page."""


def git(*args, check=True):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    try:
        result = subprocess.run(
            ["git", "-c", "core.quotepath=off", *args],
            cwd=ROOT, env=env, capture_output=True, text=True, errors="replace", timeout=120,
        )
    except subprocess.TimeoutExpired:
        raise Refused("git %s took too long" % args[0])
    if check and result.returncode != 0:
        raise Refused((result.stderr or result.stdout).strip() or "git %s failed" % args[0])
    return result


def nul_list(*args):
    return [item for item in git(*args).stdout.split("\0") if item]


def list_scripts():
    found = []
    for path in sorted(SCRIPTS.rglob("*")):
        rel = path.relative_to(SCRIPTS)
        if not path.is_file() or path.is_symlink() or rel.parts[0] == "locks":
            continue
        if "__pycache__" in rel.parts or path.name.startswith("."):
            continue
        found.append(rel.as_posix())
    return found


def read_script(rel):
    if rel not in list_scripts():
        raise Refused("No such script")
    return (SCRIPTS / rel).read_text(encoding="utf-8", errors="replace")


def save_script(name, content, overwrite):
    if not isinstance(name, str) or not SCRIPT_NAME.fullmatch(name):
        raise Refused("Use a plain file name ending in .sh, .py, .js or .mjs (no folders or spaces)")
    if not isinstance(content, str) or not content.strip():
        raise Refused("The script is empty")
    data = content.replace("\r\n", "\n").rstrip("\n").encode("utf-8") + b"\n"
    if len(data) > MAX_SCRIPT_BYTES:
        raise Refused("The script is larger than 512 KB")
    CUSTOM.mkdir(parents=True, exist_ok=True)
    target = CUSTOM / name
    if target.is_symlink():
        raise Refused("That name is a link; choose another")
    if target.exists() and not overwrite:
        raise Refused("%s already exists. Tick 'Replace' to overwrite it." % name)
    target.write_bytes(data)
    if name.endswith(".sh"):
        target.chmod(0o755)
    return "scripts/custom/" + name


def pending():
    """Everything a push would send: uncommitted changes plus commits not yet on origin."""
    branch = git("symbolic-ref", "--quiet", "--short", "HEAD", check=False).stdout.strip()
    if not branch:
        raise Refused("No branch is checked out")
    changed = set(nul_list("diff", "--cached", "--name-only", "--no-renames", "-z"))
    changed |= set(nul_list("diff", "--name-only", "--no-renames", "-z"))
    changed |= set(nul_list("ls-files", "--others", "--exclude-standard", "-z"))
    commits = git("log", "--format=%h %s", "HEAD", "--not", "--remotes=origin").stdout.splitlines()
    committed = set(nul_list("log", "--format=", "--name-only", "--no-renames", "-z",
                             "HEAD", "--not", "--remotes=origin"))
    committed = {name.strip("\n") for name in committed} - {""}
    remote = git("remote", "get-url", "origin", check=False).stdout.strip()
    # The token lets push() confirm nothing changed after you looked at the list
    state = git("status", "--porcelain=v1", "-z", "--untracked-files=all").stdout
    state += git("rev-parse", "HEAD").stdout
    for name in sorted(changed):
        path = ROOT / name
        if path.is_file():
            info = path.stat()
            state += "%s:%d:%d;" % (name, info.st_size, info.st_mtime_ns)
    return {
        "branch": branch,
        "remote": remote,
        "changes": sorted(changed),
        "commits": commits,
        "committed": sorted(committed),
        "review": hashlib.sha256(state.encode("utf-8", "surrogateescape")).hexdigest(),
    }


def check_safe(names):
    for name in names:
        if SECRET_FILE.search(name) and not name.endswith((".env.example", ".env.sample")):
            raise Refused("Not pushing: %s looks like a secrets file" % name)
        path = ROOT / name
        if not path.is_file() or path.is_symlink():
            continue
        if path.stat().st_size > MAX_PUSH_BYTES:
            raise Refused("Not pushing: %s is larger than 50 MB" % name)
        if SECRET_TEXT.search(path.read_bytes()):
            raise Refused("Not pushing: %s seems to contain a password, key or token" % name)


def push(message, review):
    info = pending()
    if not info["remote"]:
        raise Refused("This repository has no 'origin' remote")
    if review != info["review"]:
        raise Refused("Files changed since you reviewed them. Press 'Review changes' again.")
    if not info["changes"] and not info["commits"]:
        raise Refused("Nothing to push")
    check_safe(sorted(set(info["changes"]) | set(info["committed"])))
    # A secret committed and later deleted is still pushed, so read the unpushed commits too
    history = git("log", "-p", "--no-color", "--no-ext-diff", "HEAD", "--not", "--remotes=origin").stdout
    if SECRET_TEXT.search(history.encode("utf-8", "replace")):
        raise Refused("Not pushing: an unpushed commit seems to contain a password, key or token")
    if info["changes"]:
        if not isinstance(message, str) or not message.strip():
            raise Refused("Write a commit message")
        git("add", "--all")
        git("commit", "-m", message.strip())
    result = git("push", "--set-upstream", "origin", info["branch"])
    return {"branch": info["branch"], "output": (result.stderr + result.stdout).strip()}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def reply(self, status, body, content_type="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body)
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def local_host(self):
        port = self.server.server_address[1]
        return self.headers.get("Host") in ("127.0.0.1:%d" % port, "localhost:%d" % port)

    def authorised(self):
        sent = self.headers.get("X-Dashboard-Token", "")
        return secrets.compare_digest(sent.encode(), TOKEN.encode())

    def do_GET(self):
        if not self.local_host():
            return self.reply(403, {"error": "Forbidden"})
        url = urlparse(self.path)
        try:
            if url.path.startswith("/api/"):
                if not self.authorised():
                    return self.reply(403, {"error": "Reload the page"})
                if url.path == "/api/scripts":
                    return self.reply(200, {"scripts": list_scripts()})
                if url.path == "/api/script":
                    name = parse_qs(url.query).get("path", [""])[0]
                    return self.reply(200, {"content": read_script(name)})
                if url.path == "/api/changes":
                    return self.reply(200, pending())
                return self.reply(404, {"error": "Not found"})
            return self.send_page(unquote(url.path).lstrip("/") or "index.html")
        except Refused as reason:
            return self.reply(400, {"error": str(reason)})

    def send_page(self, name):
        # Only files git would publish are served, so .env and other ignored files stay private
        allowed = set(nul_list("ls-files", "-z", "--cached", "--others", "--exclude-standard"))
        path = ROOT / name
        if name not in allowed or not path.is_file() or path.is_symlink() or SECRET_FILE.search(name):
            return self.reply(404, "Not found", "text/plain")
        if name == "index.html":
            page = path.read_text(encoding="utf-8").replace("__DASHBOARD_TOKEN__", TOKEN)
            return self.reply(200, page, "text/html")
        # Everything else is shown as text, so a script or page in the repo cannot run here
        kind = mimetypes.guess_type(name)[0] or ""
        return self.reply(200, path.read_bytes(), kind if kind.startswith("image/") and "svg" not in kind else "text/plain")

    def do_POST(self):
        if not (self.local_host() and self.authorised()):
            return self.reply(403, {"error": "Reload the page"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2 * MAX_SCRIPT_BYTES:
                raise Refused("Request is empty or too large")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise Refused("Bad request")
            if self.path == "/api/scripts":
                saved = save_script(body.get("name"), body.get("content"), body.get("overwrite") is True)
                return self.reply(200, {"saved": saved})
            if self.path == "/api/push":
                return self.reply(200, push(body.get("message"), body.get("review")))
            return self.reply(404, {"error": "Not found"})
        except Refused as reason:
            return self.reply(400, {"error": str(reason)})
        except (ValueError, OSError) as problem:
            return self.reply(400, {"error": str(problem)})


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print("Workspace page: http://127.0.0.1:%d   (Ctrl+C to stop)" % args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
