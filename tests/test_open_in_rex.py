"""Run with: uv run --with slack_bolt python -m unittest discover -s tests"""
import importlib.util
import os
import unittest
from types import SimpleNamespace
from unittest import mock

try:
    import slack_bolt  # noqa: F401
except ImportError:
    slack_bolt = None

HERE = os.path.dirname(__file__)


def load():
    spec = importlib.util.spec_from_file_location("open_in_rex", os.path.join(HERE, "..", "slack", "open_in_rex.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def shortcut(ts="1797244187.814939", thread_ts=None):
    message = {"ts": ts}
    if thread_ts:
        message["thread_ts"] = thread_ts
    return {"channel": {"id": "C1"}, "message": message, "team": {"domain": "acme"}}


def conv(sid, cwd="/w", title="T"):
    return SimpleNamespace(sid=sid, cwd=cwd, title=title)


@unittest.skipIf(slack_bolt is None, "needs slack_bolt")
class OpenInRexTest(unittest.TestCase):
    def setUp(self):
        self.mod = load()
        self.rex = mock.patch.object(self.mod, "rex_ops", autospec=True).start()
        self.rex.RexError = Exception
        self.find = mock.patch.object(self.mod.claude_index, "find_thread").start()
        self.addCleanup(mock.patch.stopall)

    def tab(self, sid):
        return {"claude_session": sid, "session_id": "S-" + sid, "window_id": "W-" + sid, "block_id": "B-" + sid}

    def test_reply_matches_its_thread_root(self):
        self.find.return_value = []
        self.mod.open_in_rex(shortcut(ts="2.0", thread_ts="1.0"))
        self.find.assert_called_once_with("C1", "1.0")

    def test_no_match_returns_message(self):
        self.find.return_value = []
        self.assertIn("No Claude conversation", self.mod.open_in_rex(shortcut()))

    def test_single_open_tab_is_selected(self):
        self.find.return_value = [(conv("a"), "t")]
        self.rex.claude_tabs.return_value = [self.tab("a")]
        self.assertIsNone(self.mod.open_in_rex(shortcut()))
        self.rex.select.assert_called_once_with("S-a", "W-a", "B-a")

    def test_single_closed_conversation_is_resumed(self):
        self.find.return_value = [(conv("a", cwd="/proj", title="Fix"), "t")]
        self.rex.claude_tabs.return_value = []
        self.mod.open_in_rex(shortcut())
        self.rex.resume.assert_called_once_with("a", "/proj", "Fix")

    def test_several_open_picker_with_open_tabs_first(self):
        self.find.return_value = [(conv("closed"), "t2"), (conv("open"), "t1")]
        self.rex.claude_tabs.return_value = [self.tab("open")]
        self.mod.open_in_rex(shortcut())
        session, command = self.rex.open_picker.call_args.args
        self.assertEqual(session, "S-open")
        self.assertEqual(command[command.index("--only") + 1], "open,closed")
        self.assertIn("https://acme.slack.com/archives/C1/p1797244187814939", command[-1])

    def test_permalink_for_reply_carries_thread(self):
        link = self.mod.permalink(shortcut(ts="1797244187.814939", thread_ts="1797240000.000100"))
        self.assertEqual(link, "https://acme.slack.com/archives/C1/p1797244187814939"
                               "?thread_ts=1797240000.000100&cid=C1")


if __name__ == "__main__":
    unittest.main()
