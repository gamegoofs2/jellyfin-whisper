import unittest
from scripts.plan import BASE_KEY, RECIPE_KEY, needs_build, resolve_digest


class UpdateDetection(unittest.TestCase):
    digest = "sha256:" + "a" * 64
    recipe = "b" * 64

    def published(self, digest=None, recipe=None):
        return {"annotations": {
            BASE_KEY: digest or self.digest,
            RECIPE_KEY: recipe or self.recipe,
        }}

    def test_unchanged_schedule_skips(self):
        self.assertFalse(needs_build("schedule", self.digest, self.recipe, self.published()))

    def test_changed_upstream_rebuilds(self):
        self.assertTrue(needs_build("schedule", "sha256:" + "c" * 64, self.recipe, self.published()))

    def test_changed_recipe_rebuilds(self):
        self.assertTrue(needs_build("schedule", self.digest, "c" * 64, self.published()))

    def test_first_or_failed_publish_retries(self):
        for published in (None, {}, {"annotations": {}}):
            with self.subTest(published=published):
                self.assertTrue(needs_build("schedule", self.digest, self.recipe, published))

    def test_push_manual_and_pr_build_even_when_unchanged(self):
        for event in ("push", "workflow_dispatch", "pull_request"):
            with self.subTest(event=event):
                self.assertTrue(needs_build(event, self.digest, self.recipe, self.published()))

    def test_valid_multiarch_digest(self):
        manifest = {"digest": self.digest, "manifests": [
            {"platform": {"os": "linux", "architecture": arch}}
            for arch in ("amd64", "arm64")
        ]}
        self.assertEqual(resolve_digest(manifest), self.digest)

    def test_rejects_invalid_digest_and_missing_architectures(self):
        for manifest in ({}, {"digest": "bad"}, {"digest": self.digest}):
            with self.subTest(manifest=manifest), self.assertRaises(ValueError):
                resolve_digest(manifest)


if __name__ == "__main__":
    unittest.main()
