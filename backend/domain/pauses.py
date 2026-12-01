"""Recipient-claimed pauses inside a finished service span.

A pause removes time from the span it belongs to once, even if the same
window is claimed more than once. Work done during the pause may be credited
to another span, because that other span occupies time the paused span no
longer counts.
"""
from pydantic import AwareDatetime, BaseModel, Field, model_validator

from core.errors import DomainError
from domain import coverage, spans

Code = spans.Code


class Pause(BaseModel):
    beneficiary: str = Field(pattern=Code)
    started_at: AwareDatetime
    ended_at: AwareDatetime

    @model_validator(mode="after")
    def pause_window(self):
        length=(self.ended_at-self.started_at).total_seconds()
        if length<=0 or length%60!=0:
            raise ValueError("A claimed pause needs a positive whole number of minutes")
        return self


def list_for(conn,code):
    return conn.execute(
        "SELECT * FROM span_pauses WHERE span=%s ORDER BY started_at,ended_at,id",(code,)
    ).fetchall()


def periods(conn,span):
    return coverage.net(span,list_for(conn,span["code"]))


def withhold(conn,code,body,actor):
    span=spans.get(conn,code)
    if body.beneficiary!=span["beneficiary"]:
        raise DomainError(409,"Only the recorded recipient may acknowledge a pause")
    if not (span["started_at"]<=body.started_at and body.ended_at<=span["ended_at"]):
        raise DomainError(409,"A claimed pause must fall inside the service span")
    spans.member(conn,span["member"],lock=True)
    signed=conn.execute(
        "SELECT l.statement FROM statement_lines l WHERE l.span=%s",(code,)
    ).fetchone()
    if signed:
        raise DomainError(409,"A signed service span can no longer claim pauses")
    remaining=coverage.subtract(
        (span["started_at"],span["ended_at"]),[*[(p["started_at"],p["ended_at"]) for p in list_for(conn,code)],
                                                (body.started_at,body.ended_at)],
    )
    if coverage.minutes(remaining)<1:
        raise DomainError(409,"A pause cannot remove the whole credited service span")
    found=conn.execute(
        "INSERT INTO span_pauses(span,started_at,ended_at,claimed_by) VALUES(%s,%s,%s,%s) "
        "ON CONFLICT (span,started_at,ended_at) DO NOTHING RETURNING *",
        (code,body.started_at,body.ended_at,actor),
    ).fetchone()
    repeated=found is None
    if repeated:
        found=conn.execute(
            "SELECT * FROM span_pauses WHERE span=%s AND started_at=%s AND ended_at=%s",
            (code,body.started_at,body.ended_at),
        ).fetchone()
    return dict(found,repeated=repeated)


def net(conn,span):
    return coverage.minutes(periods(conn,span))
