"""TikTok stats + upload-to-drafts for @coldtocookedapp (TikTok sandbox app "ColdToCooked Reels").

    python3 marketing/tiktok.py login            # prints the login link
    python3 marketing/tiktok.py code <CODE>      # finish login with the code from the callback page
    python3 marketing/tiktok.py stats [n]        # followers + per-video views/likes/comments/shares
    python3 marketing/tiktok.py upload <video.mp4>   # sends the video to your TikTok inbox as a draft
    python3 marketing/tiktok.py post <video.mp4> "<caption>"   # posts directly (private until the app is audited)

Secrets never live in this repo:
  ~/.config/coldtocooked/tiktok_app.txt     CLIENT_KEY=... / CLIENT_SECRET=...
  ~/.config/coldtocooked/tiktok_tokens.json access + refresh tokens (refreshed automatically)
"""
import json, os, secrets, sys, time, urllib.error, urllib.parse, urllib.request

CFG = os.path.expanduser("~/.config/coldtocooked")
APP = dict(l.strip().split("=", 1) for l in open(f"{CFG}/tiktok_app.txt") if "=" in l)
TOKENS = f"{CFG}/tiktok_tokens.json"
REDIRECT = "https://jacksondeeter691-byte.github.io/Cold-to-Cooked-Website/tiktok-callback.html"
SCOPES = "user.info.basic,user.info.stats,video.list,video.upload,video.publish"
API = "https://open.tiktokapis.com/v2"


def http(url, data=None, headers=None, method=None, form=False):
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode() if form else json.dumps(data).encode()
    h = {"Content-Type": "application/x-www-form-urlencoded" if form else "application/json; charset=UTF-8", **(headers or {})}
    req = urllib.request.Request(url, data=body, headers=h, method=method or ("POST" if body is not None else "GET"))
    try:
        return json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}")


def save_tokens(t):
    t["expires_at"] = time.time() + int(t.get("expires_in", 0)) - 120
    with open(TOKENS, "w") as f:
        json.dump(t, f)
    os.chmod(TOKENS, 0o600)


def token():
    t = json.load(open(TOKENS))
    if time.time() > t["expires_at"]:   # access tokens last 24h; refresh tokens 365 days
        r = http(f"{API}/oauth/token/", {"client_key": APP["CLIENT_KEY"], "client_secret": APP["CLIENT_SECRET"],
                                        "grant_type": "refresh_token", "refresh_token": t["refresh_token"]}, form=True)
        if "access_token" not in r:
            sys.exit(f"Token refresh failed, run `login` again: {r}")
        save_tokens(r)
        t = r
    return t["access_token"]


def auth():
    return {"Authorization": f"Bearer {token()}"}


cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"

if cmd == "login":
    q = urllib.parse.urlencode({"client_key": APP["CLIENT_KEY"], "scope": SCOPES, "response_type": "code",
                                "redirect_uri": REDIRECT, "state": secrets.token_urlsafe(8)})
    print(f"https://www.tiktok.com/v2/auth/authorize/?{q}")

elif cmd == "code":
    r = http(f"{API}/oauth/token/", {"client_key": APP["CLIENT_KEY"], "client_secret": APP["CLIENT_SECRET"],
                                    "code": urllib.parse.unquote(sys.argv[2]), "grant_type": "authorization_code",
                                    "redirect_uri": REDIRECT}, form=True)
    if "access_token" not in r:
        sys.exit(f"Login failed: {r}")
    save_tokens(r)
    print("Connected. Scopes:", r.get("scope"))

elif cmd == "stats":
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 15
    u = http(f"{API}/user/info/?fields=display_name,follower_count,likes_count,video_count", headers=auth())
    u = u.get("data", {}).get("user", u)
    print(f"@{u.get('display_name')}: {u.get('follower_count')} followers, {u.get('likes_count')} likes, {u.get('video_count')} videos\n")
    v = http(f"{API}/video/list/?fields=id,title,create_time,duration,view_count,like_count,comment_count,share_count",
             {"max_count": min(n, 20)}, headers=auth())
    if v.get("error", {}).get("code") not in (None, "ok"):
        sys.exit(f"Video list failed: {v['error']}")
    print(f"{'date':10} {'views':>6} {'likes':>5} {'cmts':>4} {'shares':>6}  title")
    for x in v.get("data", {}).get("videos", []):
        d = time.strftime("%Y-%m-%d", time.localtime(x["create_time"]))
        print(f"{d} {x.get('view_count', 0):>6} {x.get('like_count', 0):>5} {x.get('comment_count', 0):>4} "
              f"{x.get('share_count', 0):>6}  {(x.get('title') or '')[:45]}")

elif cmd in ("upload", "post"):
    path = sys.argv[2]
    size = os.path.getsize(path)
    if size > 64 * 1024 * 1024:
        sys.exit("Video is over 64 MB; single-chunk upload only supports up to 64 MB.")
    src = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size, "total_chunk_count": 1}
    if cmd == "post":
        # TikTok requires reading the creator's allowed privacy levels before a direct post.
        # Unaudited (sandbox) apps only get SELF_ONLY; switch to Everyone in the app afterwards.
        ci = http(f"{API}/post/publish/creator_info/query/", {}, headers=auth())
        opts = ci.get("data", {}).get("privacy_level_options", [])
        if not opts:
            sys.exit(f"Creator info failed: {ci.get('error')}")
        # Unaudited apps get "unaudited_client_can_only_post_to_private_accounts" for anything but
        # SELF_ONLY. Set TIKTOK_AUDITED=1 once TikTok approves the app to post publicly.
        privacy = "PUBLIC_TO_EVERYONE" if os.environ.get("TIKTOK_AUDITED") and "PUBLIC_TO_EVERYONE" in opts else "SELF_ONLY"
        caption = sys.argv[3] if len(sys.argv) > 3 else ""
        init = http(f"{API}/post/publish/video/init/", {"post_info": {"title": caption, "privacy_level": privacy,
                    "disable_duet": False, "disable_comment": False, "disable_stitch": False,
                    "video_cover_timestamp_ms": 2400}, "source_info": src}, headers=auth())
        print("privacy:", privacy)
    else:
        init = http(f"{API}/post/publish/inbox/video/init/", {"source_info": src}, headers=auth())
    if init.get("error", {}).get("code") not in (None, "ok"):
        sys.exit(f"Upload init failed: {init['error']}")
    up, pid = init["data"]["upload_url"], init["data"]["publish_id"]
    req = urllib.request.Request(up, data=open(path, "rb").read(), method="PUT",
                                 headers={"Content-Type": "video/mp4", "Content-Range": f"bytes 0-{size - 1}/{size}"})
    urllib.request.urlopen(req, timeout=300)
    for _ in range(30):
        s = http(f"{API}/post/publish/status/fetch/", {"publish_id": pid}, headers=auth()).get("data", {})
        print("status:", s.get("status"), s.get("fail_reason") or "")
        if s.get("status") in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE", "FAILED"):
            break
        time.sleep(5)
    print("Posted to your profile." if cmd == "post" else "Open TikTok on your phone: the draft is in your inbox notifications.")

else:
    sys.exit(__doc__)
