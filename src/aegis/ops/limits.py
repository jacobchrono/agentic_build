"""UTC admission controls. Read and reserve under the queue's write transaction."""

from datetime import UTC, datetime

from pydantic import Field

from ..contracts import Strict


class BudgetExceeded(RuntimeError):
    pass


class Cap(Strict):
    micro_usd: int = Field(ge=0, le=10**12)
    tokens: int = Field(gt=0, le=10**12)
    tools: int = Field(gt=0, le=10**9)
    seconds: int = Field(gt=0, le=10**9)


class Budgets(Strict):
    task: Cap
    day: Cap
    month: Cap


LOCAL = Budgets(
    # Three bounded attempts, including any time held by a crashed worker.
    task=Cap(micro_usd=0, tokens=16000, tools=3, seconds=690),
    day=Cap(micro_usd=0, tokens=256000, tools=48, seconds=3600),
    month=Cap(micro_usd=0, tokens=6000000, tools=1200, seconds=86400),
)


def windows(now, task=None):
    day = datetime.fromtimestamp(now, UTC).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    if task is not None:
        yield "task", task, None
    yield "day", None, day.timestamp()
    yield "month", None, day.replace(day=1).timestamp()


def consumed(db, task, start):
    """Include unresolved reservations even when a previous worker crashed."""
    scope, param = ("task=?", task) if task is not None else ("at>=?", start)
    amount, tokens = db.execute(
        f"""SELECT coalesce(sum(u.amount),0),
            coalesce(sum(CASE WHEN u.settled THEN u.inputs+u.outputs
                ELSE coalesce(nullif(json_extract(e.detail,'$.tokens'),0),1000000000000) END),0)
            FROM usage u LEFT JOIN events e ON e.run=u.run AND e.task=u.task
              AND e.type='reserved' AND json_extract(e.detail,'$.id')=u.id
            WHERE u.{scope}""",
        (param,),
    ).fetchone()
    tools = db.execute(
        f"SELECT count(*) FROM events WHERE type='tool_call' AND {scope}", (param,)
    ).fetchone()[0]
    seconds = db.execute(
        f"SELECT coalesce(sum(seconds),0) FROM runtime WHERE {scope}", (param,)
    ).fetchone()[0]
    return {"micro_usd": amount, "tokens": tokens, "tools": tools, "seconds": seconds}


def admit(db, task, budgets, now, *, seconds=None, **request):
    for name, ident, start in windows(now, task):
        cap = getattr(budgets, name)
        used = consumed(db, ident, start)
        for metric, delta in request.items():
            if delta and used[metric] + delta > getattr(cap, metric):
                raise BudgetExceeded(f"{name} {metric}")
        if seconds is not None:
            seconds = min(seconds, cap.seconds - used["seconds"])
            if seconds <= 0:
                raise BudgetExceeded(f"{name} seconds")
    return seconds
