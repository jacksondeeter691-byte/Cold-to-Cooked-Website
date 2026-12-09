"""Free "What's working" scanner: finds competitor / niche posts that beat their account's usual numbers.

    python3 marketing/whats_working.py            # scan everyone in marketing/watchlist.json
    python3 marketing/whats_working.py --min 3    # only show posts at 3x+ their account's median

Instagram: Graph API Business Discovery (public business/creator accounts; likes + comments).
TikTok: yt-dlp profile listing (views). Writes marketing/whats_working.md.
"""
import json, os, statistics, subprocess, sys, time, urllib.parse, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
G, ME = "https://graph.facebook.com/v27.0", "17841469240736691"
TOKEN = open(os.path.expanduser("~/.config/coldtocooked/instagram_token.txt")).read().strip()
MIN = float(sys.argv[sys.argv.index("--min") + 1]) if "--min" in sys.argv else 2.5
watch = json.load(open(os.path.join(HERE, "watchlist.json")))


def instagram(user, n=40):
    f = (f"business_discovery.username({user}){{username,followers_count,media.limit({n})"
         "{caption,like_count,comments_count,timestamp,media_type,media_product_type,permalink}}")
    url = f"{G}/{ME}?" + urllib.parse.urlencode({"fields": f})
    try:
        d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}"}), timeout=60))
    except urllib.error.HTTPError as e:
        return None, json.loads(e.read() or b"{}").get("error", {}).get("message", "error")
    bd = d["business_discovery"]
    posts = [{"score": (m.get("like_count") or 0) + 3 * (m.get("comments_count") or 0), "metric": "likes+3×comments",
              "date": m["timestamp"][:10], "kind": m.get("media_product_type") == "REELS" and "reel" or m.get("media_type", "").lower(),
              "text": (m.get("caption") or "").replace("\n", " ")[:110], "url": m.get("permalink"),
              "detail": f"{m.get('like_count', 0)} likes, {m.get('comments_count', 0)} comments"}
             for m in bd.get("media", {}).get("data", [])]
    return {"handle": f"IG @{bd['username']}", "followers": bd.get("followers_count"), "posts": posts}, None


def tiktok(user, n=40):
    r = subprocess.run(["yt-dlp", "--flat-playlist", "-j", "--playlist-end", str(n), f"https://www.tiktok.com/@{user}"],
                       capture_output=True, text=True, timeout=180)
    rows = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
    if not rows:
        return None, (r.stderr.strip().splitlines() or ["no videos"])[-1][:120]
    posts = [{"score": x.get("view_count") or 0, "metric": "views",
              "date": time.strftime("%Y-%m-%d", time.gmtime(x["timestamp"])) if x.get("timestamp") else "",
              "kind": "video", "text": (x.get("title") or x.get("description") or "").replace("\n", " ")[:110],
              "url": x.get("url") or f"https://www.tiktok.com/@{user}/video/{x['id']}",
              "detail": f"{x.get('view_count', 0):,} views, {x.get('like_count', 0):,} likes"} for x in rows]
    return {"handle": f"TikTok @{user}", "followers": rows[0].get("channel_follower_count"), "posts": posts}, None


hits, notes = [], []
for kind, fn in (("instagram", instagram), ("tiktok", tiktok)):
    for user in watch.get(kind, []):
        acct, err = fn(user)
        if err:
            notes.append(f"- {kind} @{user}: skipped ({err})")
            continue
        scores = [p["score"] for p in acct["posts"] if p["score"] > 0]
        if len(scores) < 5:
            notes.append(f"- {acct['handle']}: not enough recent posts")
            continue
        med = statistics.median(scores)
        for p in acct["posts"]:
            if med and p["score"] >= MIN * med:
                hits.append({**p, "handle": acct["handle"], "x": p["score"] / med})
        print(f"scanned {acct['handle']} ({len(acct['posts'])} posts, median {med:,.0f} {acct['posts'][0]['metric']})")

hits.sort(key=lambda h: h["x"], reverse=True)
out = [f"# What's working ({time.strftime('%Y-%m-%d')})", "",
       f"Posts that did at least {MIN:g}× their own account's median. Biggest outliers first.", ""]
for h in hits[:40]:
    out.append(f"- **{h['x']:.1f}×** {h['handle']} · {h['date']} · {h['kind']} · {h['detail']}  \n  {h['text']}  \n  {h['url']}")
if notes:
    out += ["", "## Skipped", *notes]
open(os.path.join(HERE, "whats_working.md"), "w").write("\n".join(out) + "\n")
print(f"\n{len(hits)} outliers → marketing/whats_working.md")
