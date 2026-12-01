"""Merge independently witnessed spans into a unique time-bank statement."""
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from core.errors import DomainError
from domain import coverage, settlement_rules, spans


class Line(BaseModel):
    span: str = Field(pattern=spans.Code)
    estimate: int = Field(gt=0)
    exception_note: str | None = Field(default=None,min_length=8,max_length=200)


class Statement(BaseModel):
    code: str = Field(pattern=spans.Code)
    lines: list[Line] = Field(min_length=1,max_length=12)


def sign(conn,code,body,actor):
    spans.member(conn,code,lock=True)
    if len({row.span for row in body.lines})!=len(body.lines):
        raise DomainError(409,"A statement cannot include the same service span twice")
    matches=[(row,*settlement_rules.inspect(conn,code,row,actor)) for row in body.lines]
    ordered=sorted(
        matches,
        key=lambda item:(item[1]["started_at"],item[1]["ended_at"],item[0].span),
    )
    for first,second in zip(ordered,ordered[1:]):
        if coverage.overlap(first[2],second[2]):
            raise DomainError(409,"Selected service periods overlap within the same statement")
    total=sum(item[3] for item in ordered)
    conn.execute("INSERT INTO time_statements(code,member,verified_minutes,signed_by) VALUES(%s,%s,%s,%s)",
                 (body.code,code,total,actor))
    for row,span,periods,net,expected,limit in matches:
        conn.execute(
            "INSERT INTO statement_lines(statement,span,estimate,verified_minutes,exception_note,net_minutes,net_periods)"
            " VALUES(%s,%s,%s,%s,%s,%s,%s)",
            (body.code,row.span,row.estimate,net,row.exception_note,net,Jsonb(coverage.render(periods))),
        )
    return detail(conn,body.code)


def basis(conn,line,estimate):
    expected=estimate["expected"]
    return {
        "estimate":line["estimate"],"expected_minutes":expected["expected_minutes"],
        "support":expected["support"],"minutes_per_unit":expected["minutes_per_unit"],
        "minutes_per_km":expected["minutes_per_km"],"corpus_sha256":estimate["corpus_sha256"],
        "loo_error_p90_minutes":expected["loo_error_p90_minutes"],
        "limit_basis":expected["limit_basis"],
        "exception_note":line["exception_note"],
    }


def detail(conn,code):
    row=conn.execute("SELECT * FROM time_statements WHERE code=%s",(code,)).fetchone()
    if row is None:
        raise DomainError(404,"Verified time statement not found")
    lines=[]
    for line in conn.execute(
        "SELECT l.span,l.estimate,l.verified_minutes,l.net_minutes,l.exception_note,l.net_periods,p.started_at,p.ended_at"
        " FROM statement_lines l JOIN service_spans p ON p.code=l.span"
        " WHERE l.statement=%s ORDER BY p.started_at,p.ended_at,l.span",(code,)
    ).fetchall():
        estimate=conn.execute("SELECT * FROM duration_estimates WHERE id=%s",(line["estimate"],)).fetchone()
        if estimate is None or estimate["span"]!=line["span"]:
            raise DomainError(409,"Signed line lost its duration estimate for this span")
        lines.append(dict(line,basis=basis(conn,line,estimate)))
    total_check=sum(line["verified_minutes"] for line in lines)
    if total_check!=row["verified_minutes"]:
        raise DomainError(409,"Statement total does not match its credited net minutes")
    return dict(row,lines=lines)
