"""Copy the banner for everyone from the site into config.json, the way cocokey_admin.py config --message does:
next rev, tag r<rev>, push, purge. Each order of the site is carried out once (bannerId)."""
import json, os, subprocess, time, urllib.request


def git(*a):
    return subprocess.run(["git", *a], check=True, capture_output=True, text=True).stdout.strip()


try:
    with urllib.request.urlopen(urllib.request.Request(
            os.environ.get("BANNER_URL") or "https://coco-key.pages.dev/api/banner", headers={"User-Agent": "coco-banner"}), timeout=20) as r:
        want = json.load(r)
except (OSError, ValueError) as e:
    print("the site does not answer, next time:", e)
    raise SystemExit
if not want.get("id"):
    print("nothing asked for")
    raise SystemExit
order, message, url, only_if = (want[k] for k in ("id", "message", "url", "only_if"))
if not all(isinstance(v, str) for v in (order, message, url, only_if)) or len(order) > 64:
    raise SystemExit("unexpected answer")
if len(message) > 200 or "\n" in message or "\r" in message:
    raise SystemExit("banner text: one line, at most 200 characters")
if url and not (message and url.startswith("https://") and len(url) <= 500 and not any(c.isspace() for c in url)):
    raise SystemExit("link: https only, and only beside a text")
with open("config.json", encoding="utf-8") as f:
    cfg = json.load(f)
if cfg.get("bannerId") == order:
    print("done before")
    raise SystemExit
live = (cfg.get("message") or "").strip()
if only_if and live != only_if:
    print("another banner is live, left alone")
    raise SystemExit
if live == message and (cfg.get("messageUrl") or "") == url:
    print("already so")
    raise SystemExit
cfg["message"] = message
if url:
    cfg["messageUrl"] = url
else:
    cfg.pop("messageUrl", None)
cfg["bannerId"] = order
cfg["rev"] = int(cfg["rev"]) + 1
cfg["seq"] = max(int(time.time()), int(cfg.get("seq") or 0) + 1)
with open("config.json", "w", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")
git("add", "config.json")
git("-c", "user.name=github-actions[bot]", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
    "commit", "-q", "-m", "banner")
tag = f"r{cfg['rev']}"
git("tag", tag)
# Both or neither: a release pushed in between makes this fail, and the next run tries again.
git("push", "-q", "--atomic", "origin", "HEAD:main", f"refs/tags/{tag}")
print("pushed", tag)
if os.environ.get("GITHUB_ACTIONS"):
    try:
        urllib.request.urlopen(f"https://purge.jsdelivr.net/gh/{os.environ['GITHUB_REPOSITORY']}@main/config.json", timeout=20)
    except Exception as e:
        print("jsDelivr purge failed:", e)
