"""Copy the banner for everyone from the site into config.json, the way cocokey_admin.py config --message does:
next rev, tag r<rev>, push, purge. Each order of the site is carried out once (bannerId).
The same way the oldest version still served (minVersion) is raised once, when the site names it (floorId)."""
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


def banner(cfg):
    """Puts the order into cfg; False when there is nothing to do."""
    if not want.get("id"):
        return False
    order, message, url, only_if = (want[k] for k in ("id", "message", "url", "only_if"))
    if not all(isinstance(v, str) for v in (order, message, url, only_if)) or len(order) > 64:
        raise SystemExit("unexpected answer")
    if len(message) > 200 or "\n" in message or "\r" in message:
        raise SystemExit("banner text: one line, at most 200 characters")
    if url and not (message and url.startswith("https://") and len(url) <= 500 and not any(c.isspace() for c in url)):
        raise SystemExit("link: https only, and only beside a text")
    live = (cfg.get("message") or "").strip()
    # done before, or another banner is live, or already so
    if cfg.get("bannerId") == order or (only_if and live != only_if) or (live == message and (cfg.get("messageUrl") or "") == url):
        return False
    cfg["message"] = message
    if url:
        cfg["messageUrl"] = url
    else:
        cfg.pop("messageUrl", None)
    cfg["bannerId"] = order
    return True


# Never higher than these, whatever the site says: a slip there must not shut out 4.4 or 5.0.
FLOOR_LIMIT = {"android": 1300, "ios": 22}


def floor(cfg):
    asked = want.get("floor")
    if not asked:
        return False
    if not isinstance(asked, dict) or any(type(asked.get(k)) is not int or not 0 < asked[k] <= top for k, top in FLOOR_LIMIT.items()):
        raise SystemExit("unexpected floor")
    name = "{android}/{ios}".format(**asked)
    if cfg.get("floorId") == name:  # done before; if it was lowered again since, that stays
        return False
    for k in FLOOR_LIMIT:
        cfg[k]["minVersion"] = max(int(cfg[k].get("minVersion") or 0), asked[k])
    cfg["floorId"] = name
    return True


with open("config.json", encoding="utf-8") as f:
    cfg = json.load(f)
done = [f.__name__ for f in (banner, floor) if f(cfg)]
if not done:
    print("nothing to do")
    raise SystemExit
cfg["rev"] = int(cfg["rev"]) + 1
cfg["seq"] = max(int(time.time()), int(cfg.get("seq") or 0) + 1)
with open("config.json", "w", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")
git("add", "config.json")
git("-c", "user.name=github-actions[bot]", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
    "commit", "-q", "-m", ", ".join(done))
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
