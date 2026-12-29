"""Every translation file must mirror en.json exactly in structure.

Same key sets at every level, same placeholders, no empty strings,
and no string left identical to English unless it is a proper noun
or a unit-style label. No [%key:...%] references: Home Assistant
does not resolve them for custom integrations, so they would show
raw in dialogs (strings.json keeps them for hassfest; the shipped
translations/ files must carry the actual text).
"""

import json
import pathlib
import re
import unittest

_TRANSLATIONS = (
    pathlib.Path(__file__).resolve().parent.parent
    / "custom_components"
    / "eyedro"
    / "translations"
)

EXPECTED = {
    "en",
    "es",
    "fr",
    "de",
    "it",
    "pt",
    "nl",
    "pl",
    "ja",
    "zh-Hans",
}

# Strings allowed to match English verbatim in some languages
# (proper nouns / cognates).
_ALLOWED_IDENTICAL = {
    "config.step.reconfigure.title",  # "Reconfigure PowerEye" variants differ; kept for safety
    "selector.flow_unit.options.gallon",
    "selector.flow_unit.options.litre",  # "Litre" is also French
    "config.step.user.data.name",  # "Name" is also German/Dutch
    "config.step.user.data.port",  # "Port (optional)" cognate in German
    "config.step.reconfigure.data.port",  # same label, inlined copy
}


def _flatten(node, prefix=""):
    out = {}
    for key, value in node.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            out.update(_flatten(value, path))
        else:
            out[path] = value
    return out


def _placeholders(text):
    return sorted(re.findall(r"\{[^}]+\}|%[sd]", text))


class TestTranslations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = {
            path.stem: json.loads(path.read_text(encoding="utf-8"))
            for path in _TRANSLATIONS.glob("*.json")
        }
        cls.en = _flatten(cls.files["en"])

    def test_expected_languages_present(self):
        self.assertEqual(set(self.files), EXPECTED)

    def test_same_keys_and_placeholders_as_english(self):
        for lang, doc in sorted(self.files.items()):
            flat = _flatten(doc)
            self.assertEqual(set(flat), set(self.en), lang)
            for path, text in flat.items():
                self.assertIsInstance(text, str, f"{lang}:{path}")
                self.assertTrue(text.strip(), f"{lang}:{path} empty")
                self.assertEqual(
                    _placeholders(text),
                    _placeholders(self.en[path]),
                    f"{lang}:{path} placeholders",
                )

    def test_no_key_references(self):
        for lang, doc in sorted(self.files.items()):
            for path, text in _flatten(doc).items():
                self.assertNotIn("[%key:", text, f"{lang}:{path}")

    def test_actually_translated(self):
        for lang, doc in sorted(self.files.items()):
            if lang == "en":
                continue
            flat = _flatten(doc)
            identical = [
                path
                for path, text in flat.items()
                if text == self.en[path]
                and path not in _ALLOWED_IDENTICAL
            ]
            self.assertEqual(identical, [], f"{lang} untranslated: {identical}")


if __name__ == "__main__":
    unittest.main()
