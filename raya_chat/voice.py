"""Speech with Sarvam: dictate (speech to text) and read aloud (text to speech). No LLM is used here."""
import json, os, re
from pathlib import Path
import requests

URL = "https://api.sarvam.ai"
MAX_CHARS = 2400  # Sarvam accepts up to 2,500 characters in one request
VOICES = json.loads((Path(__file__).parent / "config" / "voices.json").read_text(encoding="utf-8"))


def _post(path, **kwargs):
    r = requests.post(URL + path, headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]}, timeout=60, **kwargs)
    if not r.ok:
        print("Sarvam error", r.status_code, r.text[:500])
    r.raise_for_status()
    return r.json()


def speech_to_text(audio, mime):
    """The language is found automatically."""
    mime = (mime or "audio/webm").split(";")[0]
    ext = mime.split("/")[-1]
    data = _post("/speech-to-text", files={"file": (f"speech.{ext}", audio, mime)},
                 data={"model": os.environ.get("STT_MODEL", "saaras:v4"), "language_code": "unknown"})
    return (data.get("transcript") or "").strip()


def split_text(text, limit=MAX_CHARS):
    parts, current = [], ""
    for sentence in re.split(r"(?<=[.!?।\n])\s*", text):
        while len(sentence) > limit:
            if current:
                parts.append(current); current = ""
            parts.append(sentence[:limit]); sentence = sentence[limit:]
        if len(current) + len(sentence) + 1 > limit:
            parts.append(current); current = ""
        current = f"{current} {sentence}".strip()
    return parts + [current] if current else parts


def text_to_speech(text, language, speaker):
    """Returns a list of base64 WAV clips, in order."""
    clips = []
    for part in split_text(text):
        clips += _post("/text-to-speech", json={"text": part, "language_code": language, "speaker": speaker,
                                                "model": os.environ.get("TTS_MODEL", "bulbul:v3")})["audios"]
    return clips
