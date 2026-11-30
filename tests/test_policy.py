import unittest

from personal_env.policy import (
    choose_destination,
    destination_allowed,
    is_dangerous,
    is_http_url,
    is_safe_app_target,
    normalize_sources,
    sources_ok,
)


class PolicyTests(unittest.TestCase):
    def test_dangerous_shell(self):
        self.assertTrue(is_dangerous("shutdown /s /t 0"))
        self.assertTrue(is_dangerous("rm -rf /"))
        self.assertFalse(is_dangerous("notepad"))

    def test_app_and_url(self):
        self.assertTrue(is_safe_app_target("notepad"))
        self.assertFalse(is_safe_app_target("cmd & whoami"))
        self.assertTrue(is_http_url("https://example.com/a"))
        self.assertFalse(is_http_url("file:///C:/Windows"))

    def test_sources_require_http(self):
        sources = normalize_sources(
            [
                {"title": "ok", "url": "https://example.com", "content": "a"},
                {"title": "bad", "url": "javascript:alert(1)"},
                {"title": "dup", "url": "https://example.com"},
            ]
        )
        self.assertEqual(len(sources), 1)
        self.assertTrue(sources_ok(sources))
        self.assertFalse(sources_ok([]))

    def test_folder_rule(self):
        rules = [{"extensions": [".pdf"], "dest": "01_Work/documents"}]
        self.assertEqual(choose_destination("notes.PDF", rules), "01_Work/documents")
        self.assertIsNone(choose_destination("notes.bin", rules))
        allowed = {"01_Work/documents"}
        self.assertTrue(destination_allowed("01_Work/documents", allowed))
        self.assertFalse(destination_allowed("../Windows", allowed))


if __name__ == "__main__":
    unittest.main()
