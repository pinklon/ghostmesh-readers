from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import verified_git_tree as objects


class VerifiedGitTreeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.git("init", "-q")
        self.blob = self.git("hash-object", "-w", "--stdin", data=b"approved")
        self.tree = self.git("mktree", data=(
            f"100644 blob {self.blob}\tfile\n120000 blob {self.blob}\tlink\n").encode())
        top = self.git("mktree", data=f"040000 tree {self.tree}\tfolder\n".encode())
        self.ref = self.git("commit-tree", top, "-m", "fixture")
        self.paths = ("folder/file", "folder/link", "folder/link/file", "missing")

    def git(self, *args, data=None):
        return subprocess.check_output(["git", "-c", "user.name=fixture", "-c",
            "user.email=fixture@example.invalid", *args], cwd=self.root, input=data).decode().strip()

    def test_complete_proof_keeps_only_regular_paths_and_ignores_replacements(self):
        replacement = self.git("commit-tree", self.tree, "-m", "replacement")
        self.git("replace", self.ref, replacement)
        self.assertEqual(objects.verified_blobs(self.root, self.ref, self.paths),
                         {"folder/file": self.blob})

    def test_substituted_commit_and_tree_bytes_fall_back(self):
        read = objects._git
        for kind in ("commit", "tree"):
            def substitute(root, *args):
                raw = read(root, *args)
                return raw + b"x" if args[:2] == ("cat-file", kind) else raw
            objects._object.cache_clear()
            objects._entries.cache_clear()
            with self.subTest(kind=kind), patch.object(objects, "_git", side_effect=substitute):
                self.assertIsNone(objects.verified_blobs(self.root, self.ref, self.paths))

    def test_incomplete_and_shallow_checkouts_request_provider(self):
        path = self.root / ".git" / "objects" / self.tree[:2] / self.tree[2:]
        path.unlink()
        self.assertIsNone(objects.verified_blobs(self.root, self.ref, self.paths))
        (self.root / ".git" / "shallow").write_text(self.ref + "\n")
        with patch.object(objects, "_object", side_effect=AssertionError("shallow proof attempted")):
            self.assertIsNone(objects.verified_blobs(self.root, self.ref, self.paths))
