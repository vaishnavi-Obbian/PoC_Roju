# Raya chat

Four features on the ROJU chat screen: AI chat in any language, history, dictate, and read aloud.

## Run it

1. Open `.env` and fill in `ANTHROPIC_API_KEY` and `SARVAM_API_KEY`.
2. In the terminal, inside this folder:

```
python -m pip install -r requirements.txt
python app.py
```

3. Open http://localhost:8000 in Chrome.

Check the code with `python -m unittest discover -s tests`

## Files

| File | Job |
| --- | --- |
| `.env` | Keys and settings. Never put it on GitHub |
| `config/prompt.txt` | Instructions for Raya |
| `config/voices.json` | Voices the user can choose |
| `agent.py` | LangGraph flow and LLM |
| `voice.py` | Dictate and read aloud with Sarvam |
| `store.py` | Chat history |
| `app.py` | Web server |
| `static/index.html` | Screen |

## Not done yet

- ROJU login. For now, each browser has its own private history.
- PostgreSQL. History is in a SQLite file.
- Ride booking. Raya says it cannot book yet.
