"""Gemini text-to-speech (free tier via Google AI Studio).

The API key is read from ~/.config/coldtocooked/gemini_key.txt (or $GEMINI_API_KEY) and is
never stored in this repo.

    python3 engine/gemini_tts.py "Text to say" out.wav --voice Puck
"""
import base64, json, os, sys, time, urllib.request, urllib.error
import numpy as np

SR = 24000
# 2.5 takes a "how to say it" direction; 3.8 reads everything literally and has a tiny free quota
MODEL = os.environ.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
DEFAULT_STYLE = "Say this like an upbeat, casual TikTok food creator talking to a friend, quick and natural"


def api_key():
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        path = os.path.expanduser("~/.config/coldtocooked/gemini_key.txt")
        key = open(path).read().strip() if os.path.exists(path) else ""
    if not key or key.startswith("PASTE_"):
        sys.exit("No Gemini API key: put it in ~/.config/coldtocooked/gemini_key.txt")
    return key


def speak(text, voice="Puck", style=DEFAULT_STYLE, retries=4):
    """Returns float32 mono audio at 24 kHz."""
    body = {
        # gemini-3.8 TTS reads every word it's given (even a system instruction), so it gets
        # the script only. The 2.5 TTS models treat a leading "how to say it" line as direction.
        "contents": [{"parts": [{"text": text if MODEL.startswith("gemini-3") or not style else f"{style}: {text}"}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
        },
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    for attempt in range(retries):
        req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": api_key()})
        try:
            data = json.load(urllib.request.urlopen(req, timeout=120))
            b64 = data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
            pcm = np.frombuffer(base64.b64decode(b64), dtype="<i2")
            return (pcm.astype(np.float32) / 32768.0)
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:300]
            if e.code == 429 and attempt < retries - 1:   # free-tier rate limit: wait and retry
                time.sleep(20 * (attempt + 1))
                continue
            sys.exit(f"Gemini TTS error {e.code}: {msg}")
    sys.exit("Gemini TTS: gave up after retries")


if __name__ == "__main__":
    import soundfile as sf
    args = sys.argv[1:]
    voice = args[args.index("--voice") + 1] if "--voice" in args else "Puck"
    sf.write(args[1], speak(args[0], voice), SR)
    print("wrote", args[1])
