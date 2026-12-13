"""Check the owner's receipt for independent review of this exact PR."""
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.request import Request, urlopen

CONTEXT = "editorial/original-art"


def sensitive(path):
    return (path.startswith(("editions/", "site/social/", "site/library/",
                             "site/assets/cards/", "docs/artwork/", "content/social"))
            or path == "content/catalog.json"
            or path.lower().endswith((".jpeg", ".jpg", ".png", ".webp", ".avif",
                                      ".gif", ".svg", ".jxl", ".heic", ".tiff")))


def accepted(statuses, head):
    # Newest first. Never look past a newer hold to find an old success.
    s = next((s for s in statuses if s["context"].lower() == CONTEXT), None)
    return bool(s and s["sha"] == head and s["state"] == "success"
                and s["creator"]["login"] == "pinklon"
                and re.fullmatch(r"sha256:[0-9a-f]{64}", s["description"] or ""))


def main():
    pr = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())["pull_request"]
    head, base = pr["head"]["sha"], pr["base"]["sha"]
    parents = subprocess.check_output(["git", "show", "-s", "--format=%P", "HEAD"],
                                      text=True).split()
    if parents != [base, head]:
        raise SystemExit("Cannot verify PR merge parents")
    paths = subprocess.check_output(["git", "diff", "--no-renames", "--name-only",
                                     "-z", base, "HEAD"]).decode().split("\0")
    if not any(map(sensitive, paths)):
        print("No editorial artwork or edition changes")
        return
    repo = os.environ["GITHUB_REPOSITORY"]
    req = Request(f"https://api.github.com/repos/{repo}/commits/{head}/statuses?per_page=100",
                  headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"]})
    with urlopen(req, timeout=20) as response:
        if not accepted(json.load(response), head):
            raise SystemExit(f"Independent original-art review required for {head}")
    print(f"Original-art receipt verified for {head}")


if __name__ == "__main__":
    main()
