#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["slack_bolt>=1.18"]
# ///
"""Slack message shortcuts "Open in Rex" and "New Claude chat in Rex", over Socket Mode."""
import logging
import os
import subprocess
import sys
import threading

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import claude_index  # noqa: E402
import rex_ops  # noqa: E402

PICKER = os.path.join(ROOT, "bin", "rex-claude-find")
APP_TOKEN_SERVICE = "rex-claude-find-slack-app"
BOT_TOKEN_SERVICE = "rex-claude-find-slack-bot"

log = logging.getLogger("open-in-rex")


def keychain(service):
    r = subprocess.run(["security", "find-generic-password", "-s", service, "-w"], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"No Keychain item {service!r}. See slack/README.md.")
    return r.stdout.strip()


def clicked_thread(shortcut):
    message = shortcut["message"]
    return shortcut["channel"]["id"], message.get("thread_ts") or message["ts"]


def permalink(shortcut):
    channel, thread_ts = clicked_thread(shortcut)
    ts = shortcut["message"]["ts"]
    link = f"https://{shortcut['team']['domain']}.slack.com/archives/{channel}/p{ts.replace('.', '')}"
    return link + (f"?thread_ts={thread_ts}&cid={channel}" if thread_ts != ts else "")


def new_chat_prompt(shortcut):
    return f"Read this Slack thread with the Slack tools, then wait for my instructions: {permalink(shortcut)}"


def open_in_rex(shortcut):
    """Returns a message for the person, or None when Rex took over."""
    channel, thread_ts = clicked_thread(shortcut)
    hits = claude_index.find_thread(channel, thread_ts)
    if not hits:
        return "No Claude conversation found for this thread. Use *New Claude chat in Rex* to start one."
    tabs = {}
    for t in rex_ops.claude_tabs():
        tabs.setdefault(t["claude_session"], t)
    # Open tabs first, then the most recent touch; find_thread already sorted by recency.
    hits.sort(key=lambda h: h[0].sid not in tabs)
    if len(hits) == 1:
        conv = hits[0][0]
        tab = tabs.get(conv.sid)
        if tab:
            rex_ops.select(tab["session_id"], tab["window_id"], tab["block_id"])
        else:
            rex_ops.resume(conv.sid, conv.cwd, conv.title or "claude")
        return None
    first_open = next((tabs[c.sid] for c, _ in hits if c.sid in tabs), None)
    session_id = first_open["session_id"] if first_open else rex_ops.claude_session()
    if not session_id:
        session_id, _, _ = rex_ops.open_tab("claude", os.path.expanduser("~"), ["zsh", "-l"])
    ids = ",".join(c.sid for c, _ in hits)
    rex_ops.open_picker(session_id, [PICKER, "pick", "--only", ids, "--new-prompt", new_chat_prompt(shortcut)])
    return None


def handle(name, work, shortcut, respond):
    try:
        message = work(shortcut)
    except rex_ops.RexError as e:
        message = f"Rex: {e}"
    except Exception:
        log.exception("%s failed", name)
        message = "Something went wrong. See ~/Library/Logs/rex-claude-find-slack.log."
    if message:
        respond(text=message, response_type="ephemeral", replace_original=False)


def new_chat(shortcut):
    rex_ops.new_conversation(new_chat_prompt(shortcut))
    return None


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = App(token=keychain(BOT_TOKEN_SERVICE))

    @app.shortcut("open_in_rex")
    def _open(ack, shortcut, respond):
        # Slack wants an answer within 3 seconds; the work can take longer.
        ack()
        handle("open_in_rex", open_in_rex, shortcut, respond)

    @app.shortcut("new_claude_chat")
    def _new(ack, shortcut, respond):
        ack()
        handle("new_claude_chat", new_chat, shortcut, respond)

    # The first scan of every transcript takes a while; do it before the first click needs it.
    threading.Thread(target=lambda: claude_index.find_thread("", ""), daemon=True).start()
    SocketModeHandler(app, keychain(APP_TOKEN_SERVICE)).start()


if __name__ == "__main__":
    main()
