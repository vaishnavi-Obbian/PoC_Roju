"""Runs without keys or internet: the LLM and Sarvam are replaced by stand-ins."""
import os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
sys.path.insert(0, str(Path(__file__).parents[1]))
import agent, app as web, voice


class FakeGraph:
    def __init__(self): self.seen = []
    def invoke(self, state):
        self.seen.append(agent.prepare(state)["messages"])
        text, lang = agent.split_language("[hi-IN]\nनमस्ते")
        return {"text": text, "language": lang}


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.graph = FakeGraph()
        self.app = web.create_app(Path(self.tmp.name) / "t.db", self.graph)
        self.api = self.app.test_client()
        p = patch.dict(os.environ, SARVAM_API_KEY="test"); p.start(); self.addCleanup(p.stop)

    def test_chat_remembers_and_history_is_private(self):
        a = self.api.post("/api/chat", json={"text": "नमस्ते"}).json
        self.assertEqual(a["message"]["language"], "hi-IN")
        self.api.post("/api/chat", json={"text": "और", "chat_id": a["chat_id"]})
        self.assertEqual([m["role"] for m in self.graph.seen[1]], ["system", "user", "assistant", "user"])
        self.assertEqual(len(self.api.get("/api/chats/" + a["chat_id"]).json), 4)
        other = self.app.test_client()
        self.assertEqual(other.get("/api/chats").json, [])
        self.assertEqual(other.get("/api/chats/" + a["chat_id"]).status_code, 404)
        self.api.delete("/api/chats/" + a["chat_id"])
        self.assertEqual(self.api.get("/api/chats").json, [])

    def test_failed_reply_saves_nothing(self):
        self.graph.invoke = MagicMock(side_effect=RuntimeError("down"))
        self.assertEqual(self.api.post("/api/chat", json={"text": "hi"}).status_code, 502)
        self.assertEqual(self.api.get("/api/chats").json, [])

    def test_dictate_request(self):
        with patch.object(voice.requests, "post") as post:
            post.return_value.json.return_value = {"transcript": "नमस्कार"}
            r = self.api.post("/api/dictate", data=b"sound", content_type="audio/webm;codecs=opus")
        self.assertEqual(r.json["text"], "नमस्कार")
        self.assertEqual(post.call_args.kwargs["data"]["language_code"], "unknown")
        self.assertEqual(post.call_args.kwargs["files"]["file"][2], "audio/webm")

    def test_read_aloud_request(self):
        a = self.api.post("/api/chat", json={"text": "hi"}).json
        with patch.object(voice.requests, "post") as post:
            post.return_value.json.return_value = {"audios": ["UklGRg=="]}
            r = self.api.post(f"/api/chats/{a['chat_id']}/messages/{a['message']['id']}/speech", json={"voice": "shubh"})
        self.assertEqual(r.json["audios"], ["UklGRg=="])
        sent = post.call_args.kwargs["json"]
        self.assertEqual((sent["text"], sent["language_code"], sent["speaker"]), ("नमस्ते", "hi-IN", "shubh"))

    def test_long_text_is_split(self):
        text = "This is a sentence. " * 400 + "x" * 5000
        parts = voice.split_text(text)
        self.assertTrue(all(0 < len(p) <= voice.MAX_CHARS for p in parts))
        self.assertEqual("".join(parts).replace(" ", ""), text.replace(" ", ""))

    def test_missing_keys_are_explained(self):
        with patch.dict(os.environ, ANTHROPIC_API_KEY="", SARVAM_API_KEY="", LLM_MODEL="anthropic:x"):
            c = web.create_app(Path(self.tmp.name) / "u.db").test_client()
            self.assertIn("ANTHROPIC_API_KEY", c.post("/api/chat", json={"text": "hi"}).json["error"])
            self.assertIn("SARVAM_API_KEY", c.post("/api/dictate", data=b"x").json["error"])

    @unittest.skipUnless(__import__("importlib.util").util.find_spec("langgraph"), "LangGraph is not installed")
    def test_langgraph_flow(self):
        llm = MagicMock(); llm.invoke.return_value.content = "[mr-IN]\nनमस्कार"
        out = agent.build_graph(llm).invoke({"history": [{"role": "user", "content": "hi"}]})
        self.assertEqual((out["text"], out["language"]), ("नमस्कार", "mr-IN"))


if __name__ == "__main__":
    unittest.main()
