"""Verify the owner's receipt for independent review of this head and base."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.request import Request, urlopen

CONTEXT = "editorial/original-art"
RESULT = "editorial/review"


def sensitive(path):
    # Keep the small set of non-rendering exceptions explicit. New inputs,
    # generators, output formats and workflows therefore require evidence.
    if path == "tests/test_art_review.py" or path.startswith("docs/artwork/"):
        return True
    if path.startswith("docs/") and path.endswith(".md"):
        return False
    if path.startswith("tests/test_") and path.endswith(".py"):
        return False
    return path not in {
        "README.md", "ARCHITECTURE.md", "INTEGRATION_PLAN.md", "WORKER_RECEIPT.md",
        "scripts/deploy_readers.py", "scripts/library_readiness.py",
        "scripts/reader_claim.py", "scripts/reader_postflight.py",
        "tools/reader-uploader/package.json", "tools/reader-uploader/package-lock.json",
    }


def receipt(head, base, digest):
    """Fit both revisions and all 32 digest bytes in a status description."""
    if not all(re.fullmatch("[a-f0-9]{40}", sha) for sha in (head, base)):
        raise ValueError("Expected full lowercase head and base commit IDs")
    if not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError("Expected a lowercase SHA-256 digest")
    encoded = base64.urlsafe_b64encode(bytes.fromhex(digest)).decode().rstrip("=")
    return f"v2 {head} {base} sha256:{encoded}"


def accepted(statuses, head, base):
    # The API returns newest first. Never search past a revocation or a bad receipt.
    status = next((s for s in statuses if s["context"].lower() == CONTEXT), None)
    if not (status and status["state"] == "success"
            and (status.get("creator") or {}).get("login") == "pinklon"):
        return False
    description = status.get("description") or ""
    match = re.fullmatch(r"v2 [0-9a-f]{40} [0-9a-f]{40} sha256:([A-Za-z0-9_-]{43})",
                         description)
    if not match:
        return False
    digest = base64.urlsafe_b64decode(match[1] + "=").hex()
    return description == receipt(head, base, digest)


def api(path, payload=None):
    repo = os.environ["GITHUB_REPOSITORY"]
    req = Request(f"https://api.github.com/repos/{repo}/{path}",
                  data=json.dumps(payload).encode() if payload else None,
                  headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                           "Content-Type": "application/json"})
    with urlopen(req, timeout=30) as response:
        return json.load(response)


def classify(number, count, head, base):
    files = []
    if 0 < count <= 3000:
        for page in range(1, (count + 99) // 100 + 1):
            files.extend(api(f"pulls/{number}/files?per_page=100&page={page}"))
    if (not files or len(files) != count
            or len({f["filename"] for f in files}) != count
            or any(not f["filename"] or (f.get("status") == "renamed"
                                         and not f.get("previous_filename")) for f in files)):
        return "failure", "Cannot verify full change list"
    if not any(sensitive(f["filename"]) or (f.get("previous_filename")
                                            and sensitive(f["previous_filename"]))
               for f in files):
        return "success", "No editorial changes"
    if accepted(api(f"commits/{head}/statuses?per_page=100"), head, base):
        return "success", "Independent receipt verified for exact head and base"
    return "pending", "Waiting for independent review of exact head and base"


def evaluate(number, head, trusted_base):
    pr = api(f"pulls/{number}")
    if pr["state"] != "open" or pr["head"]["sha"] != head or pr["base"]["ref"] != "main":
        return
    if pr["base"]["sha"] != trusted_base:
        state, description = "failure", "Trusted checkout differs from PR base"
    else:
        state, description = classify(number, pr["changed_files"], head, trusted_base)
    current = api(f"pulls/{number}")
    if current["state"] != "open" or current["head"]["sha"] != head:
        return
    if (current["base"]["ref"] != "main" or current["base"]["sha"] != trusted_base
            or current["changed_files"] != pr["changed_files"]):
        state, description = "failure", "Revision changed during review"
    api(f"statuses/{head}", dict(context=RESULT, state=state, description=description))
    print(head, state, description)


def main():
    if len(sys.argv) > 1:
        parser = argparse.ArgumentParser(description="Format an existing receipt offline")
        parser.add_argument("--description", nargs=3, required=True,
                            metavar=("HEAD", "BASE", "SHA256"))
        args = parser.parse_args()
        try:
            print(receipt(*args.description))
        except ValueError as exc:
            parser.error(str(exc))
        return
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    # The workflow only checks out refs/heads/main. Never execute the PR revision.
    trusted = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if os.environ["GITHUB_EVENT_NAME"] == "pull_request_target":
        evaluate(event["number"], event["pull_request"]["head"]["sha"], trusted)
    elif event["context"].lower() == CONTEXT:
        head = event["sha"]
        for pr in api(f"commits/{head}/pulls?per_page=100"):
            if pr["state"] == "open" and pr["head"]["sha"] == head:
                evaluate(pr["number"], head, trusted)


if __name__ == "__main__":
    main()
