"""Check the owner's receipt for independent review of this exact PR."""
import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen

CONTEXT = "editorial/original-art"


def sensitive(path):
    return (path.startswith((".github/workflows/", "scripts/check_art_review.py",
                             "scripts/test_art_review.py", "editions/", "site/social/", "site/library/",
                             "site/assets/cards/", "docs/artwork/", "content/social"))
            or path == "content/catalog.json"
            or path.lower().endswith((".jpeg", ".jpg", ".png", ".webp", ".avif",
                                      ".gif", ".svg", ".jxl", ".heic", ".tiff")))


def accepted(statuses, head):
    # Newest first. Never look past a newer hold to find an old success.
    s = next((s for s in statuses if s["context"].lower() == CONTEXT), None)
    return bool(s and s["state"] == "success"
                and s["creator"]["login"] == "pinklon"
                and re.fullmatch(re.escape(head) + r" sha256:[0-9a-f]{64}", s["description"] or ""))


def api(path, payload=None):
    repo = os.environ["GITHUB_REPOSITORY"]
    req = Request(f"https://api.github.com/repos/{repo}/{path}",
                  data=json.dumps(payload).encode() if payload else None,
                  headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                           "Content-Type": "application/json"})
    with urlopen(req, timeout=30) as response:
        return json.load(response)


def evaluate(number, head):
    pr = api(f"pulls/{number}")
    if pr["state"] != "open" or pr["head"]["sha"] != head or pr["base"]["ref"] != "main":
        return
    count = pr["changed_files"]
    files = []
    if 0 < count <= 3000:
        for page in range(1, (count + 99) // 100 + 1):
            files.extend(api(f"pulls/{number}/files?per_page=100&page={page}"))
    complete = count > 0 and len(files) == len({f["filename"] for f in files}) == count
    required = any(sensitive(f["filename"]) or sensitive(f.get("previous_filename", ""))
                   for f in files)
    if not complete:
        state, description = "failure", "Cannot verify full change list"
    elif not required:
        state, description = "success", "No editorial changes"
    elif accepted(api(f"commits/{head}/statuses?per_page=100"), head):
        state, description = "success", "Independent receipt verified for exact head"
    else:
        state, description = "pending", "Waiting for independent review of exact head"
    current = api(f"pulls/{number}")
    if any(current[key]["sha"] != pr[key]["sha"] for key in ("base", "head")):
        raise SystemExit("Revision changed during review")
    api(f"statuses/{head}", dict(context="editorial/review", state=state,
                                 description=description))
    print(head, state, description)


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    if os.environ["GITHUB_EVENT_NAME"] == "pull_request_target":
        evaluate(event["number"], event["pull_request"]["head"]["sha"])
    elif event["context"] == CONTEXT:
        head = event["sha"]
        for pr in api(f"commits/{head}/pulls?per_page=100"):
            if pr["state"] == "open" and pr["head"]["sha"] == head:
                evaluate(pr["number"], head)


if __name__ == "__main__":
    main()
