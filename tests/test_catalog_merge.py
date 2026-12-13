import unittest

from pingdiff import regions


class CatalogMergeTests(unittest.TestCase):
    def test_bundled_snapshot_is_loaded_and_public(self):
        scopes = regions._bundled_seed_scopes()
        self.assertIn("codseed:geomate-snapshot", scopes)
        self.assertIn("codseed:cod-server-list-snapshot", scopes)
        for values in scopes.values():
            self.assertTrue(values)
            for value in values:
                self.assertTrue(__import__("ipaddress").ip_network(value).is_global)

    def test_seed_sources_merge_without_duplicates(self):
        merged = regions._merge_scopes(
            {"codseed:geomate-snapshot": ["8.8.8.0/24", "1.2.3.0/24"]},
            {"codseed:geomate-snapshot": ["1.2.3.0/24", "4.5.6.0/24"]},
        )
        self.assertEqual(
            merged["codseed:geomate-snapshot"],
            ["1.2.3.0/24", "4.5.6.0/24", "8.8.8.0/24"],
        )

    def test_snapshot_is_separate_location(self):
        scopes = regions._bundled_seed_scopes()
        payload = regions.build(scopes)
        other = next(r for r in payload["regions"] if r["id"] == "other")
        seed = next(l for l in other["locations"] if l["id"] == "cod-community-seed")
        self.assertEqual(seed["name"], "Community snapshot candidates (unverified)")
        self.assertGreater(len(seed["ranges"]), 0)


if __name__ == "__main__":
    unittest.main()
