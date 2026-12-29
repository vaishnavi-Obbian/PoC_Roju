"""Chat history. Uses a SQLite file now; the same two tables can move to PostgreSQL."""
import sqlite3, time, uuid
from contextlib import contextmanager


class Store:
    def __init__(self, path):
        self.path = str(path)
        with self._db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS conversations (id TEXT PRIMARY KEY, user_id TEXT, title TEXT, updated REAL)")
            db.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, conversation_id TEXT, role TEXT, content TEXT, language TEXT)")

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def list(self, user):
        with self._db() as db:
            return [dict(r) for r in db.execute("SELECT id, title FROM conversations WHERE user_id=? ORDER BY updated DESC", (user,))]

    def messages(self, user, cid):
        """None if this chat does not belong to the user."""
        with self._db() as db:
            if not db.execute("SELECT 1 FROM conversations WHERE id=? AND user_id=?", (cid, user)).fetchone():
                return None
            return [dict(r) for r in db.execute("SELECT id, role, content, language FROM messages WHERE conversation_id=? ORDER BY id", (cid,))]

    def add_turn(self, user, cid, question, answer, language):
        """Saves the question and answer together, so a failed reply leaves nothing half saved."""
        with self._db() as db:
            if not cid:
                cid = uuid.uuid4().hex
                db.execute("INSERT INTO conversations VALUES (?,?,?,?)", (cid, user, question[:60], time.time()))
            db.execute("UPDATE conversations SET updated=? WHERE id=?", (time.time(), cid))
            q = "INSERT INTO messages (conversation_id, role, content, language) VALUES (?,?,?,?)"
            db.execute(q, (cid, "user", question, ""))
            mid = db.execute(q, (cid, "assistant", answer, language)).lastrowid
        return cid, mid

    def delete(self, user, cid):
        with self._db() as db:
            if db.execute("DELETE FROM conversations WHERE id=? AND user_id=?", (cid, user)).rowcount:
                db.execute("DELETE FROM messages WHERE conversation_id=?", (cid,))
