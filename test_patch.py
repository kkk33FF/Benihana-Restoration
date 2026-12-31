"""Offline tests with synthetic inputs. No Steam installation needed."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import installer
import sources


class PatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.aa = self.root / installer.AA
        self.aa.mkdir(parents=True)
        (self.root / "Benihana.exe").touch()
        self.catalog = self.aa / installer.CAT
        self.catalog.write_bytes(b"base")
        for override in (
            patch.dict(installer.steamfiles, {installer.CAT: installer.sha(self.catalog)}),
            patch.object(installer, "idle"),
        ):
            override.start()
            self.addCleanup(override.stop)

    def stage(self, name):
        folder = self.root / name
        extra = folder / installer.EXTRA
        extra.mkdir(parents=True)
        (extra / "pc22_voice00.bundle").write_bytes(name.encode())
        (folder / installer.CAT).write_bytes(name.encode())
        return folder

    def test_install_update_restore(self):
        installer.switch(self.aa, self.stage("one"), jp_only=True)
        self.assertIn("初代日版", installer.installed(self.root)[0])
        installer.switch(self.aa, self.stage("two"))
        self.assertEqual(self.catalog.read_bytes(), b"two")
        self.assertIn("初代汉化版", installer.installed(self.root)[0])
        installer.switch(self.aa)
        self.assertEqual(self.catalog.read_bytes(), b"base")
        self.assertFalse((self.aa / installer.EXTRA).exists())

    def test_failed_update(self):
        installer.switch(self.aa, self.stage("one"))
        with patch("installer.os.replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                installer.switch(self.aa, self.stage("two"))
        self.assertEqual(self.catalog.read_bytes(), b"one")
        installer.original(self.aa)

    def test_unknown_file_is_preserved(self):
        installer.switch(self.aa, self.stage("one"))
        extra = self.aa / installer.EXTRA / "foreign.txt"
        extra.write_bytes(b"user")
        with self.assertRaises(ValueError):
            installer.switch(self.aa)
        self.assertEqual(extra.read_bytes(), b"user")

    def test_mismatched_script(self):
        fake = self.root / sources.SCRIPT
        fake.write_bytes(b"abcd")
        with patch.dict(sources.SCRIPTS, {"ann": (4, "0" * 64)}):
            with self.assertRaisesRegex(ValueError, "内容"):
                sources.identify(str(fake))


if __name__ == "__main__":
    unittest.main()
