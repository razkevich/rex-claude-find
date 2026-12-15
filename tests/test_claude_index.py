import json
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import claude_index  # noqa: E402

SLACK = "mcp__claude_ai_Slack__"


def tool_use(id_, name, **inp):
    return {"type": "assistant", "timestamp": "2026-12-01T10:00:00Z",
            "message": {"content": [{"type": "tool_use", "id": id_, "name": SLACK + name, "input": inp}]}}


def tool_result(id_, payload, ts="2026-12-01T10:00:01Z"):
    text = json.dumps(payload).replace("/", "\\/")
    return {"type": "user", "timestamp": ts,
            "message": {"content": [{"type": "tool_result", "tool_use_id": id_, "content": [{"type": "text", "text": text}]}]}}


def user(text, ts="2026-12-01T09:00:00Z", **extra):
    return {"type": "user", "timestamp": ts, "message": {"content": text}, **extra}


class SlackRefsTest(unittest.TestCase):
    def test_read_thread_call(self):
        refs = claude_index.slack_refs([tool_use("t1", "slack_read_thread", channel_id="C1", message_ts="111.222")])
        self.assertEqual(refs, {("C1", "111.222"): "2026-12-01T10:00:00Z"})

    def test_reply_uses_thread_root(self):
        refs = claude_index.slack_refs([
            tool_use("t1", "slack_send_message", channel_id="C1", message="hi", thread_ts="100.000"),
            tool_result("t1", {"message_context": {"message_ts": "105.000", "channel_id": "C1"}}),
        ])
        self.assertEqual(set(refs), {("C1", "100.000")})

    def test_new_post_is_linked_by_its_result(self):
        refs = claude_index.slack_refs([
            tool_use("t1", "slack_send_message", channel_id="C1", message="hi"),
            tool_result("t1", {"message_link": "https://acme.slack.com/archives/C1/p1796046139015729",
                               "message_context": {"message_ts": "1796046139.015729", "channel_id": "C1"}}),
        ])
        self.assertEqual(set(refs), {("C1", "1796046139.015729")})

    def test_permalink_in_text(self):
        refs = claude_index.slack_refs([user("see https://acme.slack.com/archives/C9/p1797244187814939 please")])
        self.assertEqual(set(refs), {("C9", "1797244187.814939")})

    def test_reply_permalink_maps_to_thread(self):
        link = "https://acme.slack.com/archives/C9/p1797244187814939?thread_ts=1797240000.000100&cid=C9"
        refs = claude_index.slack_refs([user(link)])
        self.assertEqual(set(refs), {("C9", "1797240000.000100")})

    def test_read_channel_without_ts_is_ignored(self):
        self.assertEqual(claude_index.slack_refs([tool_use("t1", "slack_read_channel", channel_id="C1")]), {})

    def test_keeps_latest_touch(self):
        refs = claude_index.slack_refs([
            user("https://acme.slack.com/archives/C9/p1797244187814939", ts="2026-12-01T09:00:00Z"),
            user("again https://acme.slack.com/archives/C9/p1797244187814939", ts="2026-12-02T09:00:00Z"),
        ])
        self.assertEqual(refs[("C9", "1797244187.814939")], "2026-12-02T09:00:00Z")


class ParsePermalinkTest(unittest.TestCase):
    def test_message_link(self):
        self.assertEqual(claude_index.parse_permalink(" https://acme.slack.com/archives/C9/p1797244187814939 "),
                         ("C9", "1797244187.814939"))

    def test_reply_link_gives_thread_root(self):
        link = "https://acme.slack.com/archives/C9/p1797244187814939?thread_ts=1797240000.000100&cid=C9"
        self.assertEqual(claude_index.parse_permalink(link), ("C9", "1797240000.000100"))

    def test_plain_text(self):
        self.assertIsNone(claude_index.parse_permalink("migration"))


class ParseTest(unittest.TestCase):
    def test_messages_title_cwd(self):
        lines = [json.dumps(e) for e in [
            {"type": "ai-title", "aiTitle": "Fix CI"},
            user("<system-reminder>noise</system-reminder>hello", cwd="/work"),
            user("summary", isCompactSummary=True),
            {"type": "assistant", "timestamp": "t", "message": {"content": [{"type": "text", "text": "one"}]}},
            {"type": "assistant", "timestamp": "t", "message": {"content": [{"type": "text", "text": "two"}]}},
        ]]
        parsed = claude_index.parse(lines)
        self.assertEqual(parsed["title"], "Fix CI")
        self.assertEqual(parsed["cwd"], "/work")
        self.assertEqual([(m["role"], m["text"]) for m in parsed["messages"]],
                         [("user", "hello"), ("assistant", "one\n\ntwo")])


class FindThreadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.projects = os.path.join(self.tmp.name, "projects")
        self.cache = os.path.join(self.tmp.name, "cache")
        os.makedirs(os.path.join(self.projects, "p"))

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, sid, entries):
        path = os.path.join(self.projects, "p", sid + ".jsonl")
        with open(path, "w") as f:
            f.write("\n".join(json.dumps(e) for e in entries) + "\n")
        return path

    def test_matches_and_ranks_by_latest_touch(self):
        link = "https://acme.slack.com/archives/C1/p1000000000000001"
        self.write("old", [user(link, ts="2026-12-01T00:00:00Z", cwd="/a")])
        self.write("new", [user(link, ts="2026-12-03T00:00:00Z", cwd="/b")])
        self.write("other", [user("https://acme.slack.com/archives/C2/p1000000000000001")])
        hits = claude_index.find_thread("C1", "1000000000.000001", self.projects, self.cache)
        self.assertEqual([(c.sid, c.cwd) for c, _ in hits], [("new", "/b"), ("old", "/a")])

    def test_cache_rebuilds_when_transcript_changes(self):
        path = self.write("s", [user("nothing")])
        self.assertEqual(claude_index.find_thread("C1", "1.1", self.projects, self.cache), [])
        time.sleep(0.01)
        self.write("s", [user("https://acme.slack.com/archives/C1/p0000000001100000")])
        os.utime(path, (time.time() + 5, time.time() + 5))
        hits = claude_index.find_thread("C1", "0000000001.100000", self.projects, self.cache)
        self.assertEqual([c.sid for c, _ in hits], ["s"])


if __name__ == "__main__":
    unittest.main()
