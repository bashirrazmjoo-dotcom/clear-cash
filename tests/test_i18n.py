import ast
import pathlib
import string

import pytest

from clearcash import i18n
from clearcash.core import cleaner, security
from clearcash.core.rules import RULES
from clearcash.core.scanner import Scanner
from clearcash.translations_fa import FA
from tests.conftest import make_files

SRC = pathlib.Path(__file__).resolve().parent.parent / "clearcash"


def literal_keys():
    keys = set()
    for path in SRC.rglob("*.py"):
        if path.name == "translations_fa.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "t"
                    and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                keys.add(node.args[0].value)
    return keys


def dynamic_keys():
    keys = {"B", "KB", "MB", "GB", "TB", "Smart Cache Cleaner", "Custom folder",
            "User-defined folder - not a verified cache"}
    for rule in RULES:
        keys.add(rule.app_name)
        keys.add(rule.description)
        keys.update(loc.label for loc in rule.locations)
    for text in ("folder does not exist", "folder is a link or junction", "drive roots are not allowed",
                 "your user profile (or a parent of it) is not allowed", "this location is protected",
                 "folder contains protected locations"):
        keys.add(text)
    return keys


def fields(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def test_every_literal_string_is_translated():
    missing = sorted(k for k in literal_keys() if k not in FA)
    assert not missing, missing


def test_rule_names_labels_and_reasons_are_translated():
    skip_brand = {r.app_name for r in RULES if r.app_name not in FA and not r.system and "(" not in r.app_name}
    missing = sorted(k for k in dynamic_keys() - skip_brand if k not in FA)
    assert not missing, missing


def test_placeholders_match():
    for key, fa in FA.items():
        assert fields(key) == fields(fa), (key, fa)


def test_no_unused_translations():
    used = literal_keys() | dynamic_keys() | {r.app_name for r in RULES}
    unused = sorted(k for k in FA if k not in used)
    assert not unused, unused


def test_report_is_persian_and_keeps_paths(fake_windows):
    result = Scanner(apps_provider=list).scan()
    i18n.set_language("fa")
    text = cleaner.build_report(result.targets)
    assert "گزارش پاک‌سازی" in text and "سطل بازیافت" in text and "مگابایت" in text or "کیلوبایت" in text
    assert "Google Chrome" in text                           # brand names stay
    assert str(fake_windows / "Local") in text               # paths are never translated


def test_fmt_size_units():
    i18n.set_language("fa")
    assert cleaner.fmt_size(2048) == "2.00 کیلوبایت"
    assert cleaner.fmt_size(10) == "10 بایت"
    i18n.set_language("en")
    assert cleaner.fmt_size(2048) == "2.00 KB"


def test_unknown_language_falls_back_to_english():
    i18n.set_language("xx")
    assert i18n.language() == "en" and not i18n.is_rtl()
    assert i18n.t("Cancel") == "Cancel"
    i18n.set_language("fa")
    assert i18n.is_rtl() and i18n.t("Cancel") == "لغو"
    assert i18n.t("Some untranslated text {n}", n=3) == "Some untranslated text 3"
