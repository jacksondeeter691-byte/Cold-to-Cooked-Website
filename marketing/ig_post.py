"""Post a reel to Instagram @coldtocooked1.

    python3 marketing/ig_post.py <video.mp4> <script.json | "caption text">

Caption comes from the script's "caption" field (or the text you pass). Uses the Graph API resumable
upload; the token is read from ~/.config/coldtocooked/instagram_token.txt.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

G = "https://graph.facebook.com/v27.0"
IG = "17841469240736691"
T = open(os.path.expanduser("~/.config/coldtocooked/instagram_token.txt")).read().strip()


def req(url, params=None, method="GET", headers=None, body=None):
    data = body if body is not None else (urllib.parse.urlencode(params).encode() if params else None)
    r = urllib.request.Request(url, data=data, method=method, headers={"Authorization": f"Bearer {T}", **(headers or {})})
    try:
        return json.load(urllib.request.urlopen(r, timeout=300))
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}")


video, cap = sys.argv[1], sys.argv[2]
if cap.endswith(".json"):
    cfg = json.load(open(cap))
    cap, cover = cfg["caption"], int(cfg.get("coverAt", 2.4) * 1000)
else:
    cover = 2400
c = req(f"{G}/{IG}/media", {"media_type": "REELS", "upload_type": "resumable", "caption": cap,
                            "thumb_offset": str(cover), "share_to_feed": "true"}, "POST")
if "id" not in c:
    sys.exit(f"Container failed: {c}")
size = os.path.getsize(video)
req(c.get("uri", f"https://rupload.facebook.com/ig-api-upload/v27.0/{c['id']}"), method="POST",
    headers={"Authorization": f"OAuth {T}", "offset": "0", "file_size": str(size)}, body=open(video, "rb").read())
for _ in range(60):
    s = req(f"{G}/{c['id']}?fields=status_code,status")
    if s.get("status_code") in ("FINISHED", "ERROR", "EXPIRED"):
        break
    time.sleep(6)
if s.get("status_code") != "FINISHED":
    sys.exit(f"Processing failed: {s}")
p = req(f"{G}/{IG}/media_publish", {"creation_id": c["id"]}, "POST")
if "id" not in p:
    sys.exit(f"Publish failed: {p}")
print("Posted:", req(f"{G}/{p['id']}?fields=permalink")["permalink"])
