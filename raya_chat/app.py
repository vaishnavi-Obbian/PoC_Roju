import os, secrets, uuid
from pathlib import Path
from dotenv import load_dotenv
from flask import Flask, jsonify, request, session
import agent, voice
from store import Store

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")


def secret_key():
    f = HERE / "secret.key"
    if not f.exists():
        f.write_text(secrets.token_hex(32))
    return f.read_text().strip()


def create_app(db_file=None, graph=None):
    app = Flask(__name__)
    app.json.ensure_ascii = False
    app.config.update(SECRET_KEY=secret_key(), SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True, MAX_CONTENT_LENGTH=10 * 1024 * 1024)
    store = Store(db_file or HERE / os.environ.get("DATABASE_FILE", "raya.db"))
    made = {"graph": graph}

    def user():
        # Each browser gets its own private id. Replace this with the user id from ROJU login.
        session.permanent = True
        return session.setdefault("user", uuid.uuid4().hex)

    def problem(text, code):
        return jsonify(error=text), code

    def failed(what, err):
        print(what, "failed:", type(err).__name__, err)
        return problem(f"{what} did not work. See the terminal for the reason, then try again.", 502)

    def llm_key_missing():
        return not made["graph"] and os.environ.get("LLM_MODEL", "").startswith("anthropic:") and not os.environ.get("ANTHROPIC_API_KEY")

    @app.get("/")
    def home():
        user()
        return app.send_static_file("index.html")

    @app.get("/api/info")
    def info():
        return jsonify(voices=voice.VOICES, chat_ready=not llm_key_missing(), voice_ready=bool(os.environ.get("SARVAM_API_KEY")))

    @app.get("/api/chats")
    def chats():
        return jsonify(store.list(user()))

    @app.get("/api/chats/<cid>")
    def chat(cid):
        found = store.messages(user(), cid)
        return problem("Chat not found.", 404) if found is None else jsonify(found)

    @app.delete("/api/chats/<cid>")
    def delete(cid):
        store.delete(user(), cid)
        return "", 204

    @app.post("/api/chat")
    def talk():
        body = request.get_json(silent=True) or {}
        text, cid = str(body.get("text") or "").strip()[:4000], body.get("chat_id")
        if not text:
            return problem("Type a message first.", 400)
        old = store.messages(user(), cid) if cid else []
        if old is None:
            return problem("Chat not found.", 404)
        if llm_key_missing():
            return problem("Raya needs an AI key. Add ANTHROPIC_API_KEY to the .env file and start the app again.", 503)
        try:
            made["graph"] = made["graph"] or agent.make_agent()
            history = [{"role": m["role"], "content": m["content"]} for m in old] + [{"role": "user", "content": text}]
            result = made["graph"].invoke({"history": history})
        except Exception as err:  # any provider can fail in its own way
            return failed("Raya's reply", err)
        cid, mid = store.add_turn(user(), cid, text, result["text"], result["language"])
        return jsonify(chat_id=cid, message={"id": mid, "role": "assistant", "content": result["text"], "language": result["language"]})

    @app.post("/api/dictate")
    def dictate():
        if not os.environ.get("SARVAM_API_KEY"):
            return problem("Dictate needs SARVAM_API_KEY in the .env file.", 503)
        audio = request.get_data()
        if not audio:
            return problem("No sound was recorded.", 400)
        try:
            return jsonify(text=voice.speech_to_text(audio, request.content_type))
        except Exception as err:
            return failed("Dictate", err)

    @app.post("/api/chats/<cid>/messages/<int:mid>/speech")
    def speech(cid, mid):
        if not os.environ.get("SARVAM_API_KEY"):
            return problem("Read aloud needs SARVAM_API_KEY in the .env file.", 503)
        m = next((m for m in store.messages(user(), cid) or [] if m["id"] == mid), None)
        if not m:
            return problem("Message not found.", 404)
        wanted = (request.get_json(silent=True) or {}).get("voice")
        speaker = wanted if any(v["id"] == wanted for v in voice.VOICES) else voice.VOICES[0]["id"]
        try:
            return jsonify(audios=voice.text_to_speech(m["content"], m["language"] or "en-IN", speaker))
        except Exception as err:
            return failed("Read aloud", err)

    return app


if __name__ == "__main__":
    create_app().run(port=int(os.environ.get("PORT", 8000)))
