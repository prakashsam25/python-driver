"""Exercise version-scoped publication against a local Git Pages remote."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


DEPLOY = Path(__file__).resolve().parents[2] / "docs/_utils/deploy.sh"
VERSION = "3.29.14-scylla"


class DocsDeploymentTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.remote = self.root / "pages.git"
        self.seed = self.root / "seed"
        self.seed.mkdir()
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        config = self.root / "gitconfig"
        config.write_text("")
        environment.update(
            GIT_CONFIG_GLOBAL=str(config),
            GIT_CONFIG_NOSYSTEM="1",
            GITHUB_TOKEN="test-token",
            GITHUB_REPOSITORY="test/driver",
        )
        self.environment = patch.dict(os.environ, environment, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.git("config", "--global", "user.name", "Docs Test")
        self.git("config", "--global", "user.email", "docs@example.invalid")
        self.git("config", "--global", "commit.gpgsign", "false")
        # Rewrite only this test URL; deployment never contacts GitHub.
        self.git(
            "config",
            "--global",
            "url." + self.remote.as_uri() + ".insteadOf",
            "https://x-access-token:test-token@github.com/test/driver.git",
        )
        self.git("init", "--bare", str(self.remote))
        self.git("init", "-b", "gh-pages", str(self.seed))
        self.original = {
            "index.html": "Shared redirect",
            "stable/index.html": "Current stable documentation",
            "master/index.html": "Current branch documentation",
            "3.30.0-scylla/index.html": "Newer release",
            ".nojekyll": "",
            "CNAME": "docs.example.invalid",
            VERSION + "/index.html": "Old candidate documentation",
            VERSION + "/removed.html": "Obsolete candidate page",
        }
        for name, content in self.original.items():
            path = self.seed / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        self.git("add", ".", cwd=self.seed)
        self.git("commit", "-m", "Deployed site", cwd=self.seed)
        self.git("remote", "add", "origin", str(self.remote), cwd=self.seed)
        self.git("push", "origin", "HEAD:gh-pages", cwd=self.seed)
        self.html = self.root / "html"
        (self.html / VERSION).mkdir(parents=True)
        (self.html / VERSION / "index.html").write_text("Retained version")
        (self.html / "index.html").write_text("Stale shared redirect")
        (self.html / "stable").mkdir()
        (self.html / "stable/index.html").write_text("Stale stable snapshot")

    def git(self, *args, cwd=None):
        return subprocess.check_output(
            ["git", *args],
            cwd=cwd or self.root,
            text=True,
            stderr=subprocess.PIPE,
            timeout=20,
        ).strip()

    def deployed_tree(self):
        rows = self.git(
            "--git-dir",
            str(self.remote),
            "ls-tree",
            "-r",
            "gh-pages",
        ).splitlines()
        return {
            name: identity
            for identity, name in (row.split("\t", 1) for row in rows)
        }

    def deploy(self, name):
        working = self.root / name
        working.mkdir()
        subprocess.run(
            ["bash", str(DEPLOY), VERSION, str(self.html)],
            cwd=working,
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
        return working / "gh-pages"

    def test_release_and_delayed_retry_preserve_unrelated_site_blobs(self):
        before = self.deployed_tree()
        deployed = self.deploy("first")
        after = self.deployed_tree()
        unrelated = {
            name: identity
            for name, identity in before.items()
            if not name.startswith(VERSION + "/")
        }
        self.assertEqual(
            {
                name: identity
                for name, identity in after.items()
                if not name.startswith(VERSION + "/")
            },
            unrelated,
        )
        self.assertNotIn(VERSION + "/removed.html", after)
        self.assertEqual(
            (deployed / VERSION / "index.html").read_text(),
            "Retained version",
        )
        # A later deployment advances shared files and adds another version.
        (deployed / "stable/index.html").write_text("Later stable docs")
        (deployed / "3.31.0-scylla").mkdir()
        (deployed / "3.31.0-scylla/index.html").write_text("Later release")
        self.git("add", ".", cwd=deployed)
        self.git("commit", "-m", "Later deployment", cwd=deployed)
        self.git("push", "origin", "HEAD:gh-pages", cwd=deployed)
        before_retry = self.deployed_tree()
        commit = self.git(
            "--git-dir",
            str(self.remote),
            "rev-parse",
            "gh-pages",
        )
        self.deploy("retry")
        self.assertEqual(self.deployed_tree(), before_retry)
        self.assertEqual(
            self.git("--git-dir", str(self.remote), "rev-parse", "gh-pages"),
            commit,
        )

    def test_missing_version_cannot_replace_the_deployed_site(self):
        (self.html / VERSION / "index.html").unlink()
        before = self.deployed_tree()
        with self.assertRaises(subprocess.CalledProcessError):
            self.deploy("missing-version")
        self.assertEqual(self.deployed_tree(), before)
