# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Enamel 0.20.0 comes in, and the folder choice screens use its error message
(the Enamel 0.20.0 upgrade).

Checks: the vendored copy is at least 0.20.0 (the pin and the copies agreeing
is tests/test_enamel.py) and holds the message; onboarding's page has it, kept
on the page and empty from the start, so screen readers announce what is put
in; onboarding no longer uses Kettle Video's own error style; the baseline look
stays off. How it looks and when it shows is tests/onboarding_check.py.

Run from the repo root:  python3 -m unittest tests.test_enamel_message -v
"""

import re
import unittest
from pathlib import Path

from tools.update_enamel import pinned_version

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "ui"
VENDOR = ROOT / "vendor" / "enamel"


def page(name="index.html"):
    return (UI / name).read_text(encoding="utf-8")


class EnamelMessageTest(unittest.TestCase):
    def test_vendored_version_is_at_least_0_20_0(self):
        self.assertGreaterEqual(tuple(int(n) for n in pinned_version().split(".")), (0, 20, 0))

    def test_enamel_has_the_message(self):
        css = (VENDOR / "components" / "enamel-components.css").read_text(encoding="utf-8")
        for rule in (r"\.en-message \{", r"\.en-message:empty \{ display: none; \}", r"\.en-message--error \.en-icon \{"):
            with self.subTest(rule=rule):
                self.assertRegex(css, rule)
        self.assertIn("### Message\n", (VENDOR / "DESIGN.md").read_text(encoding="utf-8"))

    def test_onboarding_keeps_it_on_the_page_empty(self):
        onboarding = re.search(r'<main id="onboarding".*?</main>', page(), flags=re.S).group(0)
        # Nothing between the tags, not even a space: Enamel hides it only when empty.
        self.assertEqual(re.findall(r"<p [^>]*en-message[^>]*>.*?</p>", onboarding, flags=re.S),
                         ['<p class="en-message en-message--error" data-role="problem" role="status" aria-live="polite"></p>'])

    def test_onboarding_has_no_error_style_of_its_own(self):
        js = (UI / "js" / "onboarding.js").read_text(encoding="utf-8")
        self.assertNotIn("dataset.state", js)
        self.assertNotIn("data-state", js)

    def test_the_baseline_look_stays_off(self):
        sources = [page(), page("startup-error.html"),
                   *(path.read_text(encoding="utf-8") for path in sorted((UI / "js").glob("*.js")))]
        for source in sources:
            self.assertNotIn("data-en-look", source)
            self.assertNotIn("enLook", source)


if __name__ == "__main__":
    unittest.main()
