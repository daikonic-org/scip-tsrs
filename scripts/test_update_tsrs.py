"""Check that a candidate uses one published compiler version."""

import unittest
from unittest.mock import patch

from update_tsrs import latest_shared_release, release_order, update_manifest


class TsrsUpdateTests(unittest.TestCase):
    def test_waits_for_every_direct_crate(self):
        published = {
            "tsrs_ast": {"7.1.0-rc.1", "7.1.0-rc.2", "7.1.0"},
            "tsrs_compiler": {"7.1.0-rc.1", "7.1.0-rc.2"},
        }
        with patch("update_tsrs.published_releases", side_effect=published.__getitem__):
            self.assertEqual(latest_shared_release(published), "7.1.0-rc.2")

    def test_stable_sorts_after_rc_and_rc_numbers_sort_numerically(self):
        versions = ["7.1.0", "7.1.0-rc.2", "7.1.0-rc.10"]
        self.assertEqual(sorted(versions, key=release_order), [versions[1], versions[2], versions[0]])

    def test_updates_only_the_requested_exact_pins(self):
        manifest = (
            '[package]\nversion = "0.2.2"\n'
            '[dependencies]\ntsrs_compiler = "=0.24.0"\nother = "=0.24.0"\n'
        )
        result = update_manifest(manifest, "0.2.2", {"tsrs_compiler": "=0.24.0"}, "7.1.0-rc.1")
        self.assertEqual(
            result,
            '[package]\nversion = "7.1.0-rc.1"\n'
            '[dependencies]\ntsrs_compiler = "=7.1.0-rc.1"\nother = "=0.24.0"\n',
        )

        with self.assertRaisesRegex(SystemExit, "single version"):
            update_manifest(manifest, "0.2.2", {"tsrs_ast": "=0.24.0"}, "7.1.0-rc.1")
