"""Local helper for the ColdToCooked TikTok posting page.

    python3 marketing/tiktok_helper.py

Runs on http://127.0.0.1:8787 and only accepts requests from the ColdToCooked website. The page
(tiktok-post.html) shows the UI; this helper holds the app secret and tokens, which never leave this Mac.
"""
import glob, json, os, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiktok  # noqa: E402

ORIGIN = "https://jacksondeeter691-byte.github.io"
VIDEOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reels", "out")
JOBS = {}


def videos():
    files = sorted(glob.glob(os.path.join(VIDEOS, "*.mp4")), reverse=True)  # reels are numbered, newest = highest
    return [os.path.basename(f) for f in files if ".voiced" not in f]


class Handler(BaseHTTPRequestHandler):
    def cors(self):
        self.send_header("Access-Control-Allow-Origin", ORIGIN)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Private-Network", "true")

    def reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.end_headers()

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        try:
            if self.path == "/status":
                connected = os.path.exists(tiktok.TOKENS)
                self.reply(200, {"connected": connected, "login_url": tiktok.login_url()})
            elif self.path == "/creator":
                self.reply(200, tiktok.creator_info())
            elif self.path == "/stats":
                u = tiktok.check(tiktok.http(f"{tiktok.API}/user/info/?fields=display_name,avatar_url,follower_count,likes_count,video_count",
                                             headers=tiktok.auth()), "User info")["user"]
                v = tiktok.check(tiktok.http(f"{tiktok.API}/video/list/?fields=id,title,create_time,view_count,like_count,comment_count,share_count",
                                             {"max_count": 10}, headers=tiktok.auth()), "Video list")
                self.reply(200, {"user": u, "videos": v.get("videos", [])})
            elif self.path == "/videos":
                self.reply(200, {"videos": videos()})
            elif self.path.startswith("/media/"):
                name = os.path.basename(self.path[len("/media/"):])
                path = os.path.join(VIDEOS, name)
                if name not in videos():
                    return self.reply(404, {"error": "not found"})
                data = open(path, "rb").read()
                self.send_response(200)
                self.cors()
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            elif self.path.startswith("/job/"):
                self.reply(200, JOBS.get(self.path[5:], {"status": "unknown"}))
            else:
                self.reply(404, {"error": "not found"})
        except tiktok.TikTokError as e:
            self.reply(400, {"error": str(e)})

    def do_POST(self):
        try:
            b = self.body()
            if self.path == "/code":
                self.reply(200, {"scope": tiktok.exchange_code(b["code"])})
            elif self.path == "/post":
                name = os.path.basename(b["video"])
                if name not in videos():
                    return self.reply(400, {"error": "Unknown video"})
                job = os.urandom(6).hex()
                JOBS[job] = {"status": "UPLOADING"}

                def run():
                    def log(line):
                        JOBS[job] = {"status": line.split()[1] if len(line.split()) > 1 else line}
                    try:
                        # mode "draft" sends to the TikTok inbox (video.upload); otherwise direct post (video.publish)
                        info = None if b.get("mode") == "draft" else b["post_info"]
                        s = tiktok.send_video(os.path.join(VIDEOS, name), info, log=log)
                        JOBS[job] = {"status": s.get("status"), "fail_reason": s.get("fail_reason")}
                    except Exception as e:
                        JOBS[job] = {"status": "FAILED", "fail_reason": str(e)}
                threading.Thread(target=run, daemon=True).start()
                self.reply(200, {"job": job})
            else:
                self.reply(404, {"error": "not found"})
        except tiktok.TikTokError as e:
            self.reply(400, {"error": str(e)})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("ColdToCooked TikTok helper running on http://127.0.0.1:8787 (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", 8787), Handler).serve_forever()
