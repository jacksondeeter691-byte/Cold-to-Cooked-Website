"""Post a carousel to Instagram @coldtocooked1.

    python3 marketing/ig_carousel.py <name>     # e.g. 01-ranked-dinners

Images must already be live on the website at c/<name>/ig-01.jpg… (Instagram fetches them by URL).
Caption comes from marketing/carousels/scripts/<name>.json.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

G, IG = "https://graph.facebook.com/v27.0", "17841469240736691"
SITE = "https://jacksondeeter691-byte.github.io/Cold-to-Cooked-Website"
HERE = os.path.dirname(os.path.abspath(__file__))
T = open(os.path.expanduser("~/.config/coldtocooked/instagram_token.txt")).read().strip()


def req(url, params=None, method="GET"):
    r = urllib.request.Request(url, data=urllib.parse.urlencode(params).encode() if params else None, method=method,
                               headers={"Authorization": f"Bearer {T}"})
    try:
        return json.load(urllib.request.urlopen(r, timeout=120))
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}")


def wait(cid):
    for _ in range(40):
        s = req(f"{G}/{cid}?fields=status_code")
        if s.get("status_code") in ("FINISHED", "ERROR", "EXPIRED"):
            return s
        time.sleep(4)
    return s


name = sys.argv[1]
cfg = json.load(open(os.path.join(HERE, "carousels", "scripts", f"{name}.json")))
files = sorted(f for f in os.listdir(os.path.join(HERE, "carousels", "out", name)) if f.startswith("ig-"))
kids = []
for f in files:
    c = req(f"{G}/{IG}/media", {"image_url": f"{SITE}/c/{name}/{f}", "is_carousel_item": "true"}, "POST")
    if "id" not in c:
        sys.exit(f"Item {f} failed: {c}")
    kids.append(c["id"])
for k in kids:
    if wait(k).get("status_code") != "FINISHED":
        sys.exit(f"Item {k} did not finish")
c = req(f"{G}/{IG}/media", {"media_type": "CAROUSEL", "children": ",".join(kids), "caption": cfg["caption"]}, "POST")
if "id" not in c:
    sys.exit(f"Carousel failed: {c}")
if wait(c["id"]).get("status_code") != "FINISHED":
    sys.exit("Carousel did not finish processing")
p = req(f"{G}/{IG}/media_publish", {"creation_id": c["id"]}, "POST")
if "id" not in p:
    sys.exit(f"Publish failed: {p}")
print("Posted:", req(f"{G}/{p['id']}?fields=permalink")["permalink"])
