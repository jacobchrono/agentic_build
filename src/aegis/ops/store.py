"""Single-node durable workflow. No network or model work inside write transactions."""

import hashlib
import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from .limits import BudgetExceeded, admit

SWITCHES = ("workers", "schedules", "assignments", "paid")


def private_path(path: Path) -> Path:
    """Check both the configured name and its destination before creating state."""
    if any(
        part.casefold() == "docs"
        for candidate in (path.absolute(), path.resolve())
        for part in candidate.parts
    ):
        raise ValueError("Private storage required outside docs")
    return path


def state_directory() -> Path:
    return private_path(Path(os.getenv("AEGIS_STATE", "data")))


def encode(obj):
    return json.dumps(obj, allow_nan=False, sort_keys=True, separators=(",", ":"))


def digest(obj):
    return hashlib.sha256(encode(obj).encode()).hexdigest()


class LeaseLost(RuntimeError):
    pass


class Suspended(PermissionError):
    pass


def paused(db, scope):
    return (
        db.execute("SELECT 1 FROM markers WHERE name=?", ("pause:" + scope,)).fetchone()
        is not None
    )


def mark(db, name, value):
    db.execute("INSERT OR REPLACE INTO markers VALUES(?,?)", (name, encode(value)))


SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(
 id TEXT PRIMARY KEY, dedup TEXT UNIQUE, symbol TEXT, kind TEXT, created REAL,
 provider TEXT, model TEXT, state TEXT, input_hash TEXT, evidence TEXT, budget INTEGER,
 artifact TEXT, artifact_hash TEXT, review TEXT);
CREATE TABLE IF NOT EXISTS tasks(
 id INTEGER PRIMARY KEY, run TEXT REFERENCES runs(id), parent INTEGER, agent TEXT,
 stage TEXT, request TEXT, state TEXT, attempt INTEGER DEFAULT 0, ready REAL DEFAULT 0,
 lease REAL, token TEXT, result TEXT, UNIQUE(run,stage));
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY, run TEXT REFERENCES runs(id), task INTEGER, at REAL,
 type TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS usage(
 id INTEGER PRIMARY KEY, run TEXT REFERENCES runs(id), task INTEGER, at REAL,
 amount INTEGER, inputs INTEGER, outputs INTEGER, settled INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS markers(name TEXT PRIMARY KEY,value TEXT);
CREATE TABLE IF NOT EXISTS runtime(
 task INTEGER REFERENCES tasks(id), attempt INTEGER, at REAL, seconds REAL,
 PRIMARY KEY(task,attempt));
CREATE INDEX IF NOT EXISTS runtime_date ON runtime(at);
CREATE INDEX IF NOT EXISTS usage_date ON usage(at);
CREATE INDEX IF NOT EXISTS usage_task ON usage(task);
CREATE INDEX IF NOT EXISTS event_type_date ON events(type,at);
CREATE INDEX IF NOT EXISTS waiting ON tasks(state,ready);
CREATE INDEX IF NOT EXISTS history ON events(run,id);
"""


class Store:
    def __init__(self, path: Path):
        self.path = private_path(path)
        for suffix in ("", "-wal", "-shm", "-journal"):
            entry = path.with_name(path.name + suffix)
            if entry.is_symlink() or entry.is_junction() or (
                entry.is_file() and entry.stat().st_nlink > 1
            ):
                raise ValueError("Private database files cannot be linked")
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self.transaction(write=False) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)

    def control(self, scope, suspend):
        if scope not in (*SWITCHES, "all"):
            raise ValueError("Unknown control")
        with self.transaction() as db:
            for item in SWITCHES if scope == "all" else (scope,):
                if suspend:
                    mark(db, "pause:" + item, time.time())
                else:
                    db.execute("DELETE FROM markers WHERE name=?", ("pause:" + item,))

    def paused(self, scope):
        with self.transaction(False) as db:
            return paused(db, scope)

    def marker(self, name, value):
        with self.transaction() as db:
            mark(db, name, value)

    @contextmanager
    def transaction(self, write=True):
        db = sqlite3.connect(self.path, timeout=20, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def record(db, run, task, kind, detail):
        db.execute(
            "INSERT INTO events(run,task,at,type,detail) VALUES(?,?,?,?,?)",
            (run, task, time.time(), kind, encode(detail)),
        )

    def _queue(self, db, run, parent, stage, agent, request):
        cursor = db.execute(
            """INSERT INTO tasks(run,parent,stage,agent,request,state)
                    VALUES(?,?,?,?,?,'queued')""",
            (run, parent, stage, agent, encode(request)),
        )
        self.record(
            db,
            run,
            cursor.lastrowid,
            "delegated",
            {"from": parent, "to": agent, "stage": stage, "request": request},
        )

    def submit(
        self,
        packet,
        kind,
        provider,
        model,
        budget,
        key=None,
        *,
        execution=None,
        scheduled=False,
    ):
        run = uuid.uuid4().hex
        with self.transaction() as db:
            if paused(db, "assignments") or (scheduled and paused(db, "schedules")):
                raise Suspended("New assignments paused")
            if key:
                prior = db.execute(
                    "SELECT id FROM runs WHERE dedup=?", (key,)
                ).fetchone()
                if prior:
                    return prior[0]
            db.execute(
                """INSERT INTO runs(id,dedup,symbol,kind,created,provider,model,state,input_hash,evidence,budget)
                    VALUES(?,?,?,?,?,?,?,'queued',?,?,?)""",
                (
                    run,
                    key,
                    packet["symbol"],
                    kind,
                    time.time(),
                    provider,
                    model,
                    digest(packet),
                    encode(packet),
                    budget,
                ),
            )
            self.record(
                db,
                run,
                None,
                "submitted",
                {
                    "kind": kind,
                    "provider": provider,
                    "model": model,
                    "evidence": digest(packet),
                    **({"execution": execution} if execution is not None else {}),
                },
            )
            self._queue(db, run, None, "plan", "CIO", {"mandate": kind})
        return run

    @staticmethod
    def fence(db, t):
        if not db.execute(
            "SELECT 1 FROM tasks WHERE id=? AND token=? AND state='active' AND lease>?",
            (t["id"], t["token"], time.time()),
        ).fetchone():
            raise LeaseLost()

    def claim(self, provider, model, concurrency, seconds=240, *, hosted=False):
        with self.transaction() as db:
            if paused(db, "workers") or (
                (hosted or provider == "openai") and paused(db, "paid")
            ):
                return None
            now = time.time()
            for row in db.execute(
                "SELECT * FROM tasks WHERE state='active' AND lease<=?", (now,)
            ).fetchall():
                self._failure(db, row, "Lease expired", True)
            if (
                db.execute(
                    "SELECT count(*) FROM tasks WHERE state='active'"
                ).fetchone()[0]
                >= concurrency
            ):
                return None
            row = db.execute(
                """SELECT t.*,r.created,r.evidence,r.input_hash,r.kind,r.symbol FROM tasks t
               JOIN runs r ON t.run=r.id WHERE t.state='queued' AND t.ready<=?
               AND r.provider=? AND r.model=? AND r.state IN ('queued','running')
               ORDER BY t.id LIMIT 1""",
                (now, provider, model),
            ).fetchone()
            if row is None:
                return None
            t = dict(row, token=uuid.uuid4().hex, attempt=row["attempt"] + 1)
            db.execute(
                "UPDATE tasks SET state='active',lease=?,token=?,attempt=? WHERE id=?",
                (now + seconds, t["token"], t["attempt"], t["id"]),
            )
            db.execute("UPDATE runs SET state='running' WHERE id=?", (t["run"],))
            self.record(
                db,
                t["run"],
                t["id"],
                "started",
                {"agent": t["agent"], "attempt": t["attempt"]},
            )
            return t

    def begin_attempt(self, t, budgets, maximum):
        with self.transaction() as db:
            self.fence(db, t)
            now = time.time()
            seconds = admit(db, t["id"], budgets, now, seconds=maximum)
            db.execute(
                "INSERT INTO runtime VALUES(?,?,?,?)",
                (t["id"], t["attempt"], now, seconds),
            )
            t["budgets"] = budgets
            t["deadline"] = now + seconds
            return seconds

    @staticmethod
    def _elapsed(db, t):
        db.execute(
            """UPDATE runtime SET seconds=min(seconds,max(0,?-at))
            WHERE task=? AND attempt=?""",
            (time.time(), t["id"], t["attempt"]),
        )

    def emit(self, t, kind, detail):
        with self.transaction() as db:
            self.fence(db, t)
            if kind == "tool_call" and "budgets" in t:
                if time.time() >= t["deadline"]:
                    raise BudgetExceeded("Time limit")
                admit(db, t["id"], t["budgets"], time.time(), tools=1)
            self.record(db, t["run"], t["id"], kind, detail)

    def renew(self, t):
        with self.transaction() as db:
            self.fence(db, t)
            db.execute(
                "UPDATE tasks SET lease=? WHERE id=?", (time.time() + 240, t["id"])
            )

    def reserve(
        self,
        t,
        amount,
        monthly,
        *,
        tokens=0,
        token_limit=None,
        budgets=None,
        request=None,
    ):
        """Micro-USD. Uncertain charges stay reserved across restarts."""
        with self.transaction() as db:
            self.fence(db, t)
            if amount and paused(db, "paid"):
                raise Suspended("Paid inference paused")
            now = time.time()
            if budgets is not None:
                if now >= t.get("deadline", float("inf")):
                    raise BudgetExceeded("Time limit")
                admit(db, t["id"], budgets, now, micro_usd=amount, tokens=tokens)
            if token_limit is not None:
                # Keep unknown usage reserved across retries, including zero-cost local calls.
                used = db.execute(
                    """
                    SELECT COALESCE(sum(CASE WHEN u.settled THEN u.inputs+u.outputs
                        ELSE COALESCE(json_extract(e.detail,'$.tokens'), ?) END),0)
                    FROM usage u LEFT JOIN events e ON e.run=u.run AND e.type='reserved'
                        AND json_extract(e.detail,'$.id')=u.id WHERE u.run=?
                """,
                    (token_limit, t["run"]),
                ).fetchone()[0]
                if tokens <= 0 or used + tokens > token_limit:
                    raise BudgetExceeded("Token limit")
            start = (
                datetime.fromtimestamp(now, UTC)
                .replace(day=1, hour=0, minute=0, second=0, microsecond=0)
                .timestamp()
            )
            remaining = db.execute(
                """SELECT budget-COALESCE((SELECT sum(amount) FROM usage WHERE run=runs.id),0)
                   FROM runs WHERE id=?""",
                (t["run"],),
            ).fetchone()[0]
            spent = db.execute(
                "SELECT COALESCE(sum(amount),0) FROM usage WHERE at>=?", (start,)
            ).fetchone()[0]
            if not 0 <= amount <= remaining or (amount and amount > monthly - spent):
                raise BudgetExceeded()
            cursor = db.execute(
                "INSERT INTO usage(run,task,at,amount) VALUES(?,?,?,?)",
                (t["run"], t["id"], now, amount),
            )
            self.record(
                db,
                t["run"],
                t["id"],
                "reserved",
                {"id": cursor.lastrowid, "micro_usd": amount, "tokens": tokens},
            )
            if request is not None:
                self.record(db, t["run"], t["id"], "model_request", request)
            return cursor.lastrowid

    def settle(self, t, charge, inputs, outputs, cost):
        with self.transaction() as db:
            self.fence(db, t)
            row = db.execute(
                """SELECT amount, json_extract(e.detail,'$.tokens') FROM usage u
                   JOIN events e ON e.run=u.run AND e.type='reserved' AND json_extract(e.detail,'$.id')=u.id
                   WHERE u.id=? AND u.task=? AND settled=0""",
                (charge, t["id"]),
            ).fetchone()
            if not row or min(inputs, outputs, cost) < 0:
                raise ValueError("Invalid usage receipt")
            db.execute(
                "UPDATE usage SET settled=1,amount=?,inputs=?,outputs=? WHERE id=?",
                (cost, inputs, outputs, charge),
            )
            self.record(
                db,
                t["run"],
                t["id"],
                "usage",
                {"id": charge, "input": inputs, "output": outputs, "micro_usd": cost},
            )
        if cost > row[0] or (row[1] and inputs + outputs > row[1]):
            raise BudgetExceeded()

    def finish(self, t, result, children=(), artifact=None):
        """Commit result and handoffs in one transaction. No untracked work in between."""
        with self.transaction() as db:
            self.fence(db, t)
            if "deadline" in t and time.time() > t["deadline"]:
                raise BudgetExceeded("Time limit")
            self._elapsed(db, t)
            run = t["run"]
            db.execute(
                "UPDATE tasks SET result=?,state='done',token=NULL,lease=NULL WHERE id=?",
                (encode(result), t["id"]),
            )
            self.record(db, run, t["id"], "completed", result)
            for stage, agent, request in children:
                self._queue(db, run, t["id"], stage, agent, request)
            if artifact is not None:
                if db.execute(
                    "SELECT 1 FROM tasks WHERE run=? AND state!='done'", (run,)
                ).fetchone():
                    raise ValueError("Unfinished dependencies")
                db.execute(
                    "UPDATE runs SET artifact=?,artifact_hash=?,state='draft' WHERE id=?",
                    (encode(artifact), digest(artifact), run),
                )
                self.record(
                    db,
                    run,
                    t["id"],
                    "draft",
                    {"sha256": digest(artifact), "vetoes": artifact["vetoes"]},
                )

    def _failure(self, db, t, error, retry):
        self._elapsed(db, t)
        again = retry and t["attempt"] < 3
        db.execute(
            """UPDATE tasks SET state=?,ready=?,token=NULL,lease=NULL WHERE id=?""",
            ("queued" if again else "failed", time.time() + 2 ** t["attempt"], t["id"]),
        )
        self.record(
            db,
            t["run"],
            t["id"],
            "retry" if again else "failed",
            {"error": error, "attempt": t["attempt"]},
        )
        if not again:
            db.execute("UPDATE runs SET state='failed' WHERE id=?", (t["run"],))
            db.execute(
                "UPDATE tasks SET state='cancelled',token=NULL WHERE run=? AND state IN ('active','queued')",
                (t["run"],),
            )

    def fail(self, t, error, retry):
        with self.transaction() as db:
            self.fence(db, t)
            self._failure(db, t, error, retry)

    def release(self, t):
        """A pause can interrupt paid admission after an earlier local turn."""
        with self.transaction() as db:
            self.fence(db, t)
            self._elapsed(db, t)
            db.execute(
                "UPDATE tasks SET state='queued',lease=NULL,token=NULL WHERE id=?",
                (t["id"],),
            )
            self.record(db, t["run"], t["id"], "suspended", {})

    def history(self):
        with self.transaction(False) as db:
            return [
                dict(r)
                for r in db.execute("""SELECT r.id,r.symbol,r.kind,r.created,r.provider,r.model,r.state,r.artifact_hash,
                COALESCE(sum(u.amount),0) micro_usd FROM runs r LEFT JOIN usage u ON r.id=u.run
                GROUP BY r.id ORDER BY r.created DESC""")
            ]

    def detail(self, run):
        with self.transaction(False) as db:
            db.execute("BEGIN")
            return self.read_detail(db, run)

    @staticmethod
    def read_detail(db, run):
        """Share the same checked trace reader across a multi-run snapshot."""
        row = db.execute("SELECT * FROM runs WHERE id=?", (run,)).fetchone()
        if not row:
            raise KeyError(run)
        data = dict(row)
        for table in ("tasks", "usage", "events"):
            data[table] = [
                dict(x)
                for x in db.execute(
                    f"SELECT * FROM {table} WHERE run=? ORDER BY id", (run,)
                )
            ]
            for record in data[table]:
                record.pop("token", None)
                for key in ("request", "result", "detail"):
                    if record.get(key):
                        record[key] = json.loads(record[key])
        for key in ("evidence", "artifact", "review"):
            if data[key]:
                data[key] = json.loads(data[key])
        if digest(data["evidence"]) != data["input_hash"] or (
            data["artifact"] and digest(data["artifact"]) != data["artifact_hash"]
        ):
            raise ValueError("Integrity check failed")
        return data

    def approve(self, run, sha, human):
        from .verification import verify

        with self.transaction() as db:
            row = db.execute("SELECT * FROM runs WHERE id=?", (run,)).fetchone()
            if (
                not row
                or row["state"] != "draft"
                or not human.strip()
                or row["provider"] == "mock"
            ):
                raise PermissionError("Ineligible draft")
            # The write lock prevents the read-only WAL snapshot from racing a change.
            try:
                evidence = verify(self.detail(run))
            except (ValueError, IndexError, KeyError, TypeError) as exc:
                raise PermissionError("Incomplete or altered execution record") from exc
            if (
                sha != evidence["artifact_hash"]
                or evidence["review_issues"]
                or evidence["unsettled"]
            ):
                raise PermissionError("Evidence mismatch, unresolved usage or veto")
            approval = {"sha256": sha, "reviewer": human, "at": time.time()}
            db.execute(
                "UPDATE runs SET state='reviewed',review=? WHERE id=?",
                (encode(approval), run),
            )
            self.record(db, run, None, "human_review", approval)
