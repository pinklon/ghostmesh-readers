"""Verify selected regular-file identities against a caller-supplied Git commit SHA."""
from functools import lru_cache
import hashlib
import os
from pathlib import Path
import re
import subprocess


def _git(root: Path, *args: str) -> bytes:
    return subprocess.run(
        ["git", "--no-replace-objects", *args], cwd=root, check=True, timeout=4,
        capture_output=True, env={**os.environ, "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1"},
    ).stdout


@lru_cache(maxsize=192)
def _object(root: Path, kind: str, oid: str) -> bytes:
    raw = _git(root, "cat-file", kind, oid)
    header = f"{kind} {len(raw)}\0".encode("ascii")
    if hashlib.sha1(header + raw).hexdigest() != oid:
        raise ValueError("Git object identity mismatch")
    return raw


@lru_cache(maxsize=192)
def _entries(root: Path, oid: str) -> dict[bytes, tuple[bytes, str]]:
    tree = _object(root, "tree", oid)
    offset = 0
    entries = {}
    while offset < len(tree):
        end = tree.index(b"\0", offset)
        mode, name = tree[offset:end].split(b" ", 1)
        child = tree[end + 1:end + 21]
        if not name or b"/" in name or name in entries or len(child) != 20:
            raise ValueError("Malformed Git tree")
        entries[name] = mode, child.hex()
        offset = end + 21
    return entries


def verified_blobs(root: Path, ref: str, paths: tuple[str, ...]) -> dict[str, str] | None:
    """None requests the provider fallback. An absent/nonregular proven path stays absent."""
    if not re.fullmatch(r"[0-9a-f]{40}", ref):
        return None
    try:
        if _git(root, "rev-parse", "--is-shallow-repository").strip() != b"false":
            return None
        commit = _object(root, "commit", ref)
        header = re.fullmatch(rb"tree ([0-9a-f]{40})", commit.partition(b"\n")[0])
        if header is None:
            return None
        root_tree = header[1].decode("ascii")
        regular = {}
        for path in paths:
            tree = root_tree
            parts = path.encode().split(b"/")
            for index, component in enumerate(parts):
                entry = _entries(root, tree).get(component)
                if entry is None:
                    break
                mode, oid = entry
                if index == len(parts) - 1 and mode in (b"100644", b"100755"):
                    regular[path] = oid
                if mode != b"40000":
                    break
                tree = oid
        return regular
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
