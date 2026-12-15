"""Rex operations shared by the picker and the Slack process."""
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
SESSION_LABEL = "claude"
PICKER_BOUNDS = [0.08, 0.08, 0.84, 0.84]
REX_BUNDLE_ID = "com.superlogical.rex"


class RexError(Exception):
    pass


def run(*args, check=True):
    try:
        r = subprocess.run(["rex", *args], capture_output=True, text=True, timeout=20)
    except FileNotFoundError:
        raise RexError("The rex command isn't on PATH.")
    except subprocess.TimeoutExpired:
        raise RexError("Rex didn't answer in time. Is it running?")
    if check and r.returncode != 0:
        raise RexError(r.stderr.strip() or f"rex {args[0]} failed")
    return r


def call(*args):
    """Run a rex command that prints JSON; None if it fails."""
    r = run(*args, check=False)
    if r.returncode != 0:
        return None
    try:
        return json.loads(r.stdout)
    except ValueError:
        return None


def claude_session_id(session_id, block_id):
    data = call("block", "call", "-s", session_id, "-b", block_id, "program_resume_records") or {}
    for rec in data.get("records", []):
        if rec.get("program") == "claude" and rec.get("chosen", True):
            cmd = rec.get("command") or []
            for i, arg in enumerate(cmd):
                if arg in ("--resume", "-r", "--session-id") and i + 1 < len(cmd) and UUID.match(cmd[i + 1]):
                    return cmd[i + 1]
    return None


def block_title(session_id, block_id):
    return (call("block", "call", "-s", session_id, "-b", block_id, "title") or {}).get("title") or ""


def sessions():
    return (call("ls", "--json") or {}).get("sessions", [])


def claude_tabs():
    """Every pane running Claude Code, with the Claude conversation it holds."""
    blocks = []
    for s in sessions():
        for b in (call("block", "ls", "-s", s["session_id"], "--json") or {}).get("blocks", []):
            if b.get("creator_name") == "com.superlogical.terminal":
                blocks.append((s, b))

    def probe(item):
        s, b = item
        sid = claude_session_id(s["session_id"], b["block_id"])
        if not sid:
            return None
        return {
            "block_id": b["block_id"],
            "window_id": b.get("window_id"),
            "session_id": s["session_id"],
            "session_label": s.get("label") or "",
            "title": block_title(s["session_id"], b["block_id"]),
            "claude_session": sid,
        }

    with ThreadPoolExecutor(16) as pool:
        return [t for t in pool.map(probe, blocks) if t]


def app_client():
    for c in (call("client", "ls", "--json") or {}).get("clients", []):
        if (c.get("info") or {}).get("kind") == "app":
            return c["client_id"]
    raise RexError("The Rex app isn't running.")


def bring_to_front():
    subprocess.run(["open", "-b", REX_BUNDLE_ID], capture_output=True)


def select(session_id, window_id=None, block_id=None):
    """Show a session (and tab) in the Rex app. Needs Remote Control turned on in Rex."""
    if block_id:
        run("focus", "-s", session_id, block_id, check=False)
    args = ["-C", app_client(), "do", "session.select", f"session_id={session_id}"]
    if window_id:
        args.append(f"window_id={window_id}")
    r = run(*args, check=False)
    if r.returncode != 0:
        msg = r.stderr.strip()
        if "Remote Control" in msg:
            msg = "Turn on Remote Control in Rex's Settings → General so tabs can be switched from outside the app."
        raise RexError(msg or "Rex couldn't switch tabs.")
    bring_to_front()


def claude_session():
    """The session that new and resumed conversations open in, or None if it doesn't exist yet."""
    for s in sessions():
        if s.get("label") == SESSION_LABEL:
            return s["session_id"]
    return None


def open_tab(name, cwd, command):
    """Open a tab running command in the claude session, creating the session if needed. Returns its ids."""
    sid = claude_session()
    if sid:
        out = call("window", "new", name, "-s", sid, "-c", cwd, "--json", "--", *command)
        if not out:
            raise RexError("Rex couldn't open a tab.")
        return sid, out.get("window_id"), (out.get("block_ids") or [None])[0]
    out = call("new", SESSION_LABEL, "-c", cwd, "--window", name, "--json", "--", *command)
    if not out:
        raise RexError("Rex couldn't create the claude session.")
    first = (out.get("initial_windows") or [{}])[0]
    return out["session_id"], first.get("window_id"), (first.get("block_ids") or [None])[0]


def resume(claude_sid, cwd, name="claude"):
    cwd = cwd if cwd and os.path.isdir(cwd) else os.path.expanduser("~")
    session_id, window_id, block_id = open_tab(name, cwd, ["claude", "--resume", claude_sid])
    select(session_id, window_id, block_id)


def new_conversation(prompt, name="slack"):
    session_id, window_id, block_id = open_tab(name, os.path.expanduser("~"), ["claude", prompt])
    select(session_id, window_id, block_id)


def open_picker(session_id, command):
    """Show session_id in the app and open the picker over its current tab."""
    select(session_id)
    layer = {
        "bounds": PICKER_BOUNDS,
        "focus": True,
        "layout": {"block": {"flavor": "com.superlogical.terminal.shell", "options": {"command": command}}},
    }
    r = run("api", "call", "-s", session_id, "session.new_layer", json.dumps(layer), check=False)
    if r.returncode != 0:
        raise RexError(r.stderr.strip() or "Rex couldn't open the picker.")
