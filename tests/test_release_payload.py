# SPDX-License-Identifier: CC0-1.0
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from release_payload import MANIFEST, REQUIRED_FILES, approved_payload


class ReleasePayloadTest(unittest.TestCase):
    def clone(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        destination = Path(temp.name)
        for source in approved_payload(ROOT):
            target = destination / source.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            copyfile(source, target)
        return destination

    def test_current_checkout_contains_required_files(self):
        self.assertTrue(REQUIRED_FILES.issubset(
            path.relative_to(ROOT).as_posix() for path in approved_payload(ROOT)))

    def test_unlisted_research_and_artwork_are_rejected(self):
        destination = self.clone()
        for name in ('Guide.pdf', 'new.svg', 'Research.md', 'dump.rom'):
            path = destination / 'Development' / name
            with self.subTest(path=path):
                path.write_bytes(b'sample')
                with self.assertRaisesRegex(ValueError, 'Unapproved release file'):
                    approved_payload(destination)
                path.unlink()

    def test_listed_rom_is_not_a_supported_asset(self):
        destination = self.clone()
        manifest = destination / MANIFEST
        entries = json.loads(manifest.read_text())
        name = 'Development/dump.rom'
        (destination / name).write_bytes(b'example')
        entries[name] = sha256(b'example').hexdigest()
        manifest.write_text(json.dumps(entries))
        with self.assertRaisesRegex(ValueError, 'Unsupported release asset type'):
            approved_payload(destination)

    def test_substituted_asset_and_missing_font_license_are_rejected(self):
        destination = self.clone()
        (destination / 'Development/fonts/Bescii-Mono.woff2').write_bytes(b'invalid')
        with self.assertRaisesRegex(ValueError, 'approved SHA-256'):
            approved_payload(destination)
        destination = self.clone()
        (destination / 'Development/fonts/BESCII-LICENCE.txt').unlink()
        with self.assertRaisesRegex(ValueError, 'Release file missing'):
            approved_payload(destination)

    def test_renamed_binary_and_symlink_are_rejected(self):
        destination = self.clone()
        (destination / 'Development/index.html').write_bytes(b'PK\x03\x04')
        with self.assertRaisesRegex(ValueError, 'archive payload'):
            approved_payload(destination)
        destination = self.clone()
        (destination / 'Development/attached').symlink_to(destination / 'README.md')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            approved_payload(destination)
