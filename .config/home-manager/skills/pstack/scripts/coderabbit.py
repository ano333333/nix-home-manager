"""One CodeRabbit status pass or an hourly review request for a GitHub PR."""

import argparse
import json
import subprocess
from datetime import datetime, timezone

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("action", choices=["status", "request"])
parser.add_argument("repo", help="OWNER/REPO")
parser.add_argument("pr", type=int)
args = parser.parse_args()
root = f"repos/{args.repo}"
pull = f"{root}/pulls/{args.pr}"
command = "@coderabbitai review"


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", path]))


def pages(path):
    data = subprocess.check_output(["gh", "api", "--paginate", "--slurp", path])
    return [item for page in json.loads(data) for item in page]


pr = api(pull)
if pr["state"] != "open":
    raise SystemExit("PR closed. Stop monitoring.")

comments = pages(f"{root}/issues/{args.pr}/comments?per_page=100")
last = max((c["created_at"] for c in comments if c["body"].strip() == command), default=None)
wait = 0
if last:
    sent = datetime.fromisoformat(last.replace("Z", "+00:00"))
    wait = max(0, 3600 - int((datetime.now(timezone.utc) - sent).total_seconds()))

head = pr["head"]["sha"]
print(json.dumps(dict(head=head, last_request=last, wait_seconds=wait)), flush=True)
if args.action == "request":
    if not wait:
        subprocess.run(["gh", "pr", "comment", str(args.pr), "--repo", args.repo,
                        "--body", command], check=True)
    raise SystemExit

for kind, items in [
    ("conversation", comments),
    ("review", pages(f"{pull}/reviews?per_page=100")),
    ("inline", pages(f"{pull}/comments?per_page=100")),
]:
    for item in items:
        if (item.get("user") or {}).get("login") in ("coderabbitai", "coderabbitai[bot]"):
            fields = ("id", "html_url", "created_at", "updated_at", "submitted_at",
                      "commit_id", "in_reply_to_id", "state", "body")
            print(json.dumps({"kind": kind, **{k: item[k] for k in fields if k in item}},
                             ensure_ascii=False))

subprocess.run(["gh", "pr", "view", str(args.pr), "--repo", args.repo,
                "--json", "headRefOid,statusCheckRollup"], check=True)
