import sys
import types
import unittest
from unittest import mock

# Stub optional runtime dependencies so unit tests run cleanly without Notion/dotenv installed
sys.modules.setdefault("dotenv", types.SimpleNamespace(load_dotenv=lambda *a, **k: None))
sys.modules.setdefault("notion_client", types.SimpleNamespace(Client=object))
sys.modules.setdefault("mistletoe", types.SimpleNamespace(span_token=types.SimpleNamespace(_root_node=None)))
sys.modules.setdefault(
    "mistletoe.block_token",
    types.SimpleNamespace(BlockToken=object, tokenize=lambda lines: []),
)
sys.modules.setdefault(
    "md2notion.NotionPyRenderer",
    types.SimpleNamespace(NotionPyRenderer=object),
)

from notionify.md2notion import Md2NotionUploader


class FakeCodeType:
    _type = "code"


class FakeNotionBlocksChildren:
    def __init__(self):
        self.calls = []

    def append(self, block_id, children):
        self.calls.append((block_id, children))
        return {"results": []}


class FakeNotion:
    def __init__(self):
        self.blocks = types.SimpleNamespace(children=FakeNotionBlocksChildren())


class CodeBlockUploadTests(unittest.TestCase):
    def setUp(self):
        self.uploader = Md2NotionUploader()
        self.notion = FakeNotion()

    def test_code_block_with_empty_or_unknown_language_falls_back_to_plain_text(self):
        for raw_lang in ("", "   ", "prompt", "unknown_lang", None):
            self.notion.blocks.children.calls.clear()
            desc = {
                "type": FakeCodeType,
                "language": raw_lang,
                "title_plaintext": "(defun hello () (print 'hi))",
            }
            self.uploader.uploadBlock(desc, self.notion, "page-1")
            self.assertEqual(len(self.notion.blocks.children.calls), 1)
            _, children = self.notion.blocks.children.calls[0]
            self.assertEqual(children[0]["code"]["language"], "plain text")
            self.assertEqual(
                children[0]["code"]["rich_text"][0]["text"]["content"],
                "(defun hello () (print 'hi))",
            )

    def test_code_block_with_language_aliases_and_math_delimiters_does_not_crash(self):
        code_body = "$$x + y$$\nprint('**bold** _italic_ `inline`')"
        desc = {
            "type": FakeCodeType,
            "language": "Py",
            "title_plaintext": code_body,
        }
        self.uploader.uploadBlock(desc, self.notion, "page-1")
        _, children = self.notion.blocks.children.calls[0]
        self.assertEqual(children[0]["code"]["language"], "python")
        # Code content must be preserved verbatim without equation/annotation mangling
        full_text = "".join(rt["text"]["content"] for rt in children[0]["code"]["rich_text"])
        self.assertEqual(full_text, code_body)

    def test_long_code_block_is_chunked_within_notion_2000_char_limit(self):
        long_code = "a" * 4500
        desc = {
            "type": FakeCodeType,
            "language": "lisp",
            "title_plaintext": long_code,
        }
        self.uploader.uploadBlock(desc, self.notion, "page-1")
        _, children = self.notion.blocks.children.calls[0]
        rich_text = children[0]["code"]["rich_text"]
        self.assertEqual(children[0]["code"]["language"], "lisp")
        self.assertEqual(len(rich_text), 3)
        for item in rich_text:
            self.assertLessEqual(len(item["text"]["content"]), 2000)
        self.assertEqual("".join(rt["text"]["content"] for rt in rich_text), long_code)


if __name__ == "__main__":
    unittest.main()
