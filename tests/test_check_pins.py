"""Exercise the isolated CLI with synthetic pin files and no package downloads."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECKER = Path(__file__).resolve().parents[1] / "scripts" / "check_pins.py"
DIGEST = "--hash=sha256:" + "a" * 64
OTHER = "--hash=sha256:" + "b" * 64
VALID = f"Example_Pkg==1.2.3 {DIGEST}"


class TestCheckPins(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "PRIVATE_FILE.txt"

    def invoke(self, expected, text=None):
        if text is not None:
            self.path.write_bytes(text.encode("utf-8"))
        result = subprocess.run(
            [sys.executable, "-I", "-S", CHECKER, self.path],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(result.returncode, expected, result.stderr)
        self.assertEqual(bool(result.stderr), expected != 0)
        self.assertEqual(bool(result.stdout), expected == 0)
        self.assertNotIn("PRIVATE", result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout or result.stderr

    def test_multiple_projects_and_hashes(self):
        text = f"# reviewed\r\n{VALID} {OTHER}\r\n\r\nx==2.post1 {DIGEST}\r\n"
        self.assertIn("2 project", self.invoke(0, text))

    def test_multiline_hashes(self):
        result = self.invoke(0, f"example==1 \\\n    {DIGEST} \\\n    {OTHER}")
        self.assertIn("1 project", result)
        self.assertTrue(
            result.startswith("Format only. Artifact contents were not checked.")
        )

    def test_inline_encoding_comment_is_not_a_hash(self):
        for suffix in ("# coding: ascii", "# -*- coding=ascii -*-"):
            with self.subTest(suffix=suffix):
                result = self.invoke(1, f"{VALID} {suffix}")
                self.assertIn("line 1: expected only SHA-256 hash options", result)

    def test_empty_sets(self):
        for text in ("", "  \n# empty\n"):
            self.invoke(1, text)

    def test_duplicate_normalized_project(self):
        out = self.invoke(1, f"{VALID}\n# review\nexample.-pkg==2 {OTHER}")
        self.assertIn("line 3: duplicate project", out)

    def test_requires_exact_versions(self):
        for pin in ("demo", "demo>=1", "demo==1.*", "demo===1", "demo==", "demo==1..2"):
            with self.subTest(pin=pin):
                self.invoke(1, f"{pin} {DIGEST}")

    def test_rejects_missing_or_malformed_hashes(self):
        for option in (
            "",
            DIGEST[:-1],
            DIGEST + "0",
            DIGEST[:-1] + "x",
            DIGEST.replace("sha256", "md5"),
            DIGEST + " --hash=bad",
        ):
            with self.subTest(option=option):
                self.invoke(1, f"example==1 {option}")

    def test_no_index_includes_or_local_sources(self):
        for item in (
            "--index-url https://PRIVATE.invalid/",
            "-r PRIVATE.txt",
            "-c PRIVATE.txt",
            "-e ./PRIVATE",
            "demo @ file:///PRIVATE",
            "./PRIVATE.whl",
            "--trusted-host PRIVATE.invalid",
        ):
            with self.subTest(item=item):
                self.invoke(1, f"{item}\n{VALID}")
        self.invoke(1, f"{VALID} --extra-index-url https://PRIVATE.invalid")

    def test_no_conditionals_or_substitution(self):
        for pin in ("demo[extra]==1", "demo==1;python_version>'3'", "demo==${PRIVATE}"):
            self.invoke(1, f"{pin} {DIGEST}")

    def test_bad_continuations(self):
        for text in (
            VALID + " \\",
            "example==1\\\n" + DIGEST,
            "example==1 \\\n# comment\n" + DIGEST,
            VALID + " \\  \n" + OTHER,
        ):
            self.invoke(1, text)

    def test_unambiguous_text(self):
        for text in (
            VALID.replace(" ", "\t"),
            VALID + "\x00",
            "# coding: latin1\n" + VALID,
            "# café\n" + VALID,
            VALID + " # inline",
        ):
            self.invoke(1, text)

    def test_encoding_declarations_are_rejected_on_any_comment_line(self):
        for newline in ("\n", "\r", "\r\n"):
            with self.subTest(newline=newline):
                comments = ["# review", "# target"]
                self.invoke(0, newline.join([*comments, "# reviewed", VALID]))
                for declaration in ("# coding: ascii", "# -*- coding=ascii -*-"):
                    text = newline.join([*comments, declaration, VALID])
                    self.assertIn("line 3: encoding declarations", self.invoke(1, text))

    def test_missing_file_and_directory(self):
        self.invoke(2)
        self.path.mkdir()
        self.invoke(2)

    def test_symlink(self):
        target = self.path.with_suffix(".txt.bak")
        target.write_text(VALID, encoding="ascii")
        try:
            self.path.symlink_to(target)
        except OSError:
            self.skipTest("symlinks unavailable")
        self.invoke(2)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "named pipes unavailable")
    def test_named_pipe(self):
        os.mkfifo(self.path)
        self.invoke(2)
