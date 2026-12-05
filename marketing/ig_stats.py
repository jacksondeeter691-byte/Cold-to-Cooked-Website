"""Per-reel Instagram stats for @coldtocooked1.

    python3 marketing/ig_stats.py [limit]

Token is read from ~/.config/coldtocooked/instagram_token.txt (never stored in this repo).
"""
import json, os, sys, urllib.request

G = "https://graph.facebook.com/v27.0"
IG = "17841469240736691"
TOKEN = open(os.path.expanduser("~/.config/coldtocooked/instagram_token.txt")).read().strip()
METRICS = "views,reach,saved,shares,total_interactions,ig_reels_avg_watch_time"


def get(path):
    req = urllib.request.Request(f"{G}/{path}", headers={"Authorization": f"Bearer {TOKEN}"})
    return json.load(urllib.request.urlopen(req, timeout=30))


limit = int(sys.argv[1]) if len(sys.argv) > 1 else 15
acct = get(f"{IG}?fields=username,followers_count,media_count")
print(f"@{acct['username']}: {acct['followers_count']} followers, {acct['media_count']} posts\n")
print(f"{'date':10} {'views':>6} {'reach':>6} {'watch':>6} {'likes':>5} {'saves':>5} {'shares':>6}  caption")
for m in get(f"{IG}/media?fields=id,caption,timestamp,like_count&limit={limit}")["data"]:
    try:
        s = {x["name"]: x["values"][0]["value"] for x in get(f"{m['id']}/insights?metric={METRICS}")["data"]}
    except Exception as e:
        print(m["timestamp"][:10], "stats unavailable:", e)
        continue
    watch = (s.get("ig_reels_avg_watch_time") or 0) / 1000
    cap = (m.get("caption") or "").replace("\n", " ")[:40]
    print(f"{m['timestamp'][:10]} {s.get('views', 0):>6} {s.get('reach', 0):>6} {watch:>5.1f}s "
          f"{m.get('like_count', 0):>5} {s.get('saved', 0):>5} {s.get('shares', 0):>6}  {cap}")
