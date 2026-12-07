"""Persistent publishing queue. Approval is bound to an exact package."""
import hashlib, json, sqlite3
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone, timedelta
from .books import validate_package, digest

def now(): return datetime.now(timezone.utc).isoformat()

class Store:
    def __init__(self,path):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY, folder TEXT UNIQUE NOT NULL, title TEXT NOT NULL,
                fingerprint TEXT UNIQUE NOT NULL, state TEXT NOT NULL DEFAULT 'review',
                approval TEXT, created TEXT NOT NULL, submitted TEXT);
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)
            if 'kdp_draft' not in {row[1] for row in db.execute('PRAGMA table_info(books)')}:
                db.execute('ALTER TABLE books ADD COLUMN kdp_draft TEXT')
    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,timeout=10); db.row_factory=sqlite3.Row
        try:
            with db: yield db
        finally: db.close()
    def add(self,folder):
        folder=Path(folder).resolve(); m=validate_package(folder)
        try:
            with self.connect() as db:
                cur=db.execute("INSERT INTO books(folder,title,fingerprint,created) VALUES(?,?,?,?)",
                    (str(folder),m["title"],m["production_fingerprint"],now()))
                return cur.lastrowid
        except sqlite3.IntegrityError as e: raise ValueError("A duplicate production fingerprint or package is already in the queue.") from e
    def list(self):
        with self.connect() as db: return [dict(row) for row in db.execute("SELECT * FROM books ORDER BY id DESC")]
    def get(self,ident):
        with self.connect() as db: row=db.execute("SELECT * FROM books WHERE id=?",(ident,)).fetchone()
        if row is None: raise ValueError("Unknown queue entry.")
        return dict(row)
    def approve(self,ident):
        row=self.get(ident); folder=Path(row["folder"]); validate_package(folder)
        token=digest(folder/"listing.json")
        with self.connect() as db:
            cur=db.execute("UPDATE books SET state='approved',approval=? WHERE id=? AND state IN ('review','approved')",(token,ident))
            if not cur.rowcount: raise ValueError("Submitted packages cannot be reapproved.")
    def ready(self,ident):
        row=self.get(ident); folder=Path(row["folder"])
        validate_package(folder)
        if row["state"]!="approved" or row["approval"]!=digest(folder/"listing.json"):
            raise ValueError("Review and approve the current package first.")
        return folder
    def submitted(self,ident):
        self.ready(ident)
        with self.connect() as db:
            cur=db.execute("UPDATE books SET state='submitted',submitted=? WHERE id=? AND state='approved'",(now(),ident))
            if not cur.rowcount: raise ValueError("Package already submitted.")
    def save_setting(self,key,value):
        with self.connect() as db: db.execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,json.dumps(value)))
    def setting(self,key,default=None):
        with self.connect() as db: row=db.execute("SELECT value FROM settings WHERE key=?",(key,)).fetchone()
        return json.loads(row[0]) if row else default

    def record_draft(self,ident):
        self.ready(ident)
        with self.connect() as db:
            db.execute("UPDATE books SET kdp_draft=COALESCE(kdp_draft,?) WHERE id=? AND state='approved'",(now(),ident))
    def weekly_counts(self,current=None):
        current=current or datetime.now(timezone.utc)
        current=current.astimezone(timezone.utc)
        start=(current-timedelta(days=(current.weekday()+1)%7)).replace(hour=0,minute=0,second=0,microsecond=0)
        end=start+timedelta(days=7)
        with self.connect() as db:
            drafts=db.execute("SELECT COUNT(*) FROM books WHERE kdp_draft>=? AND kdp_draft<?",(start.isoformat(),end.isoformat())).fetchone()[0]
            submits=db.execute("SELECT COUNT(*) FROM books WHERE submitted>=? AND submitted<?",(start.isoformat(),end.isoformat())).fetchone()[0]
        return drafts,submits,end
