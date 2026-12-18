import importlib.machinery
import importlib.util
import os
import unittest

PATH = os.path.join(os.path.dirname(__file__), "..", "bin", "rex-claude-find")


def load():
    loader = importlib.machinery.SourceFileLoader("rex_claude_find", PATH)
    spec = importlib.util.spec_from_loader("rex_claude_find", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class QueryTermsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.terms = staticmethod(load().query_terms)

    def test_words(self):
        self.assertEqual(self.terms("logical replication"), ["logical", "replication"])

    def test_phrase_kept_whole(self):
        self.assertEqual(self.terms('"logical replication" cutover'), ["logical replication", "cutover"])

    def test_unclosed_quote_runs_to_end(self):
        self.assertEqual(self.terms('cutover "short read'), ["cutover", "short read"])

    def test_empty_quotes_ignored(self):
        self.assertEqual(self.terms('"" x'), ["x"])

    def test_slack_link_is_not_text(self):
        self.assertEqual(self.terms("https://acme.slack.com/archives/C1/p1797244187814939"), [])


if __name__ == "__main__":
    unittest.main()
