"""Read Claude Code transcripts: messages, Slack thread references and working folder, cached per conversation."""
import glob
import json
import os
import re

PROJECTS = os.path.expanduser("~/.claude/projects")
DEFAULT_CACHE = os.path.expanduser("~/.cache/rex-claude-find")
# Bump when the cached format changes, so old caches are rebuilt.
CACHE_VERSION = 2

NOISE_TAGS = (
    "system-reminder", "task-notification", "local-command-stdout", "local-command-stderr",
    "local-command-caveat", "command-name", "command-message", "command-args",
    "bash-input", "bash-stdout", "bash-stderr", "user-prompt-submit-hook",
)
NOISE_RE = re.compile(r"<(%s)>.*?</\1>" % "|".join(NOISE_TAGS), re.S)
INTERRUPTED_RE = re.compile(r"^\[Request interrupted by user[^\]]*\]$", re.M)

SLACK_TOOLS = ("slack_read_thread", "slack_read_channel", "slack_send_message", "slack_send_message_draft")
PERMALINK_RE = re.compile(
    r"https://[a-z0-9-]+\.slack\.com/archives/([A-Z0-9]+)/p(\d{10})(\d{6})(?:\?[^\s\"'<>)\]]*?thread_ts=(\d+\.\d+))?"
)
TS_RE = re.compile(r"^\d+\.\d+$")


def message_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text")
    return ""


def clean(text):
    text = NOISE_RE.sub("", text)
    text = INTERRUPTED_RE.sub("", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _ts(value):
    return value if isinstance(value, str) and TS_RE.match(value) else None


def _tool_name(name):
    return name.rsplit("__", 1)[-1] if isinstance(name, str) else ""


def _result_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(c.get("text", "") for c in content if isinstance(c, dict))
    return ""


def slack_refs(entries):
    """Slack threads the transcript touched, as {(channel, thread_ts): latest transcript timestamp}."""
    refs = {}
    calls = {}

    def add(channel, thread_ts, seen):
        if channel and thread_ts:
            key = (channel, thread_ts)
            if seen >= refs.get(key, ""):
                refs[key] = seen

    for e in entries:
        seen = e.get("timestamp", "")
        content = (e.get("message") or {}).get("content")
        blocks = content if isinstance(content, list) else []
        for b in blocks:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "tool_use" and _tool_name(b.get("name")) in SLACK_TOOLS:
                inp = b.get("input") or {}
                channel = inp.get("channel_id")
                thread = _ts(inp.get("thread_ts")) or _ts(inp.get("message_ts"))
                add(channel, thread, seen)
                calls[b.get("id")] = (channel, _ts(inp.get("thread_ts")))
            elif b.get("type") == "tool_result" and b.get("tool_use_id") in calls:
                channel, thread = calls[b["tool_use_id"]]
                text = _result_text(b.get("content"))
                try:
                    ctx = json.loads(text).get("message_context") or {}
                except (ValueError, AttributeError):
                    ctx = {}
                root = thread or _ts(ctx.get("thread_ts")) or _ts(ctx.get("message_ts"))
                add(ctx.get("channel_id") or channel, root, seen)
        # Tool results keep JSON-escaped slashes, so normalise before looking for links.
        raw = json.dumps(content, ensure_ascii=False).replace("\\\\/", "/").replace("\\/", "/")
        for m in PERMALINK_RE.finditer(raw):
            channel, secs, micros, thread = m.groups()
            add(channel, thread or f"{secs}.{micros}", seen)
    return refs


def parse_permalink(text):
    """(channel, thread_ts) for a Slack message link, using the thread root for replies; None otherwise."""
    m = PERMALINK_RE.search(text.strip())
    if not m:
        return None
    channel, secs, micros, thread = m.groups()
    return channel, thread or f"{secs}.{micros}"


def parse(lines):
    """One pass over transcript lines: title, working folder, cleaned messages and Slack refs."""
    title, cwd, msgs, entries = "", "", [], []
    for raw in lines:
        try:
            e = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        entries.append(e)
        t = e.get("type")
        if t in ("ai-title", "custom-title"):
            title = e.get("customTitle") or e.get("aiTitle") or title
            continue
        if e.get("cwd") and not cwd:
            cwd = e["cwd"]
        if t not in ("user", "assistant") or e.get("isMeta") or e.get("isCompactSummary"):
            continue
        text = clean(message_text((e.get("message") or {}).get("content")))
        if not text:
            continue
        if msgs and msgs[-1]["role"] == t == "assistant":
            msgs[-1]["text"] += "\n\n" + text
        else:
            msgs.append({"role": t, "ts": e.get("timestamp", ""), "text": text})
    refs = [[c, ts, seen] for (c, ts), seen in sorted(slack_refs(entries).items())]
    return {"title": title, "cwd": cwd, "messages": msgs, "slack": refs}


def _write(path, data, as_json=True):
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        if as_json:
            json.dump(data, f)
        else:
            f.write(data)
    # Rename so a picker and the Slack process indexing at the same time never see half a file.
    os.replace(tmp, path)


class Conversation:
    def __init__(self, cache, sid, transcript, meta):
        self.sid = sid
        self.transcript = transcript
        self.title = meta["title"]
        self.cwd = meta["cwd"]
        self.slack = meta["slack"]
        self.mtime = meta["mtime"]
        self.txt = os.path.join(cache, sid + ".txt")
        self.msgs = os.path.join(cache, sid + ".msgs.json")


def conversation(sid, transcript, cache=DEFAULT_CACHE):
    """The cached view of one transcript, rebuilt if the transcript changed."""
    os.makedirs(cache, exist_ok=True)
    meta_path = os.path.join(cache, sid + ".meta.json")
    mtime = os.path.getmtime(transcript)
    meta = None
    try:
        with open(meta_path) as f:
            meta = json.load(f)
    except (OSError, ValueError):
        pass
    fresh = (meta and meta.get("version") == CACHE_VERSION and meta.get("mtime") == mtime
             and os.path.exists(os.path.join(cache, sid + ".txt"))
             and os.path.exists(os.path.join(cache, sid + ".msgs.json")))
    if not fresh:
        with open(transcript, errors="replace") as f:
            parsed = parse(f)
        _write(os.path.join(cache, sid + ".msgs.json"), parsed["messages"])
        _write(os.path.join(cache, sid + ".txt"), "\n".join(m["text"] for m in parsed["messages"]) + "\n", False)
        meta = {"version": CACHE_VERSION, "mtime": mtime, "title": parsed["title"], "cwd": parsed["cwd"],
                "slack": parsed["slack"]}
        _write(meta_path, meta)
    return Conversation(cache, sid, transcript, meta)


def transcripts(projects=PROJECTS):
    """Every top-level conversation transcript, newest copy per conversation id."""
    found = {}
    for path in glob.glob(os.path.join(projects, "*", "*.jsonl")):
        sid = os.path.basename(path)[:-6]
        if sid not in found or os.path.getmtime(path) > os.path.getmtime(found[sid]):
            found[sid] = path
    return found


def transcript_path(sid, projects=PROJECTS):
    hits = glob.glob(os.path.join(projects, "*", sid + ".jsonl"))
    return max(hits, key=os.path.getmtime) if hits else None


def find_thread(channel, thread_ts, projects=PROJECTS, cache=DEFAULT_CACHE):
    """Conversations that touched the thread, most recent touch first, as (conversation, last touched)."""
    hits = []
    for sid, path in transcripts(projects).items():
        conv = conversation(sid, path, cache)
        seen = [s for c, ts, s in conv.slack if c == channel and ts == thread_ts]
        if seen:
            hits.append((conv, max(seen)))
    hits.sort(key=lambda h: h[1], reverse=True)
    return hits
