"""Device-only translation drafts. A stale worker cannot overwrite a newer revision."""
import json
import sqlite3
from contextlib import closing
from uuid import uuid4


class Drafts:
    def __init__(self, directory, scope):
        self.file = directory / "translation-drafts.sqlite"
        self.scope = scope

    def connect(self):
        db = sqlite3.connect(self.file)
        db.execute("CREATE TABLE IF NOT EXISTS draft (id TEXT PRIMARY KEY, scope TEXT, rev INTEGER, payload TEXT)")
        return db

    def list(self):
        with closing(self.connect()) as db:
            return [dict(json.loads(data), id=key, revision=rev) for key, rev, data in db.execute(
                "SELECT id,rev,payload FROM draft WHERE scope=? ORDER BY rowid DESC", (self.scope,))]

    def save(self, job):
        payload = json.dumps({k: v for k, v in job.items() if k not in ("id", "revision")}, ensure_ascii=False)
        with closing(self.connect()) as db, db:
            if job["revision"] == 0:
                db.execute("INSERT INTO draft VALUES (?,?,1,?)", (job["id"], self.scope, payload))
            elif db.execute("UPDATE draft SET rev=rev+1,payload=? WHERE id=? AND scope=? AND rev=?",
                            (payload, job["id"], self.scope, job["revision"])).rowcount != 1:
                raise ValueError("Çeviri kaydı değişti")
        job["revision"] += 1

    def start(self, text, dst):
        job = dict(id=str(uuid4()), revision=0, original=text, dst=dst, source="auto", done={}, state="running")
        self.save(job)
        return job

    def remove(self, job):
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM draft WHERE id=? AND scope=? AND rev=?", (job["id"], self.scope, job["revision"]))
