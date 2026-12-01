"""Prohibit overlapping service, duplicate credit, and unseen exceptions."""
from core.errors import DomainError
from domain import coverage, duration, pauses, spans


def stored(conn,member,exclude):
    """Net periods of an already signed span, from what the signature recorded."""
    rows=conn.execute(
        "SELECT l.span,l.net_periods,p.started_at,p.ended_at FROM statement_lines l "
        "JOIN service_spans p ON p.code=l.span WHERE p.member=%s AND l.span<>%s",
        (member,exclude),
    ).fetchall()
    result=[]
    for row in rows:
        if row["net_periods"]:
            result.append(coverage.restore(row["net_periods"]))
        else:
            result.append([(row["started_at"],row["ended_at"])])
    return result


def inspect(conn,member,row,actor):
    span=spans.get(conn,row.span)
    proof=conn.execute("SELECT * FROM beneficiary_proofs WHERE span=%s",(row.span,)).fetchone()
    if span["member"]!=member or proof is None or actor in {span["filed_by"],proof["recorded_by"]}:
        raise DomainError(409,"Current member, complete receipt and separate coordinator required")
    model=duration.get(conn,row.estimate)
    if model["span"]!=row.span:
        raise DomainError(409,"Time estimate applies to another service span")
    expected=model["expected"]
    limit=expected.get("loo_error_p90_minutes")
    if limit is None:
        raise DomainError(409,"Time estimate lacks a leave-one-out out-of-band limit; request a fresh fit")
    periods=pauses.periods(conn,span)
    net=coverage.minutes(periods)
    if net<1:
        raise DomainError(409,"Claimed pauses leave no whole minute to credit")
    if abs(net-expected["expected_minutes"])>limit:
        if not row.exception_note:
            raise DomainError(409,"Out-of-band net duration requires an explicit coordinator note")
    for prior in stored(conn,member,span["code"]):
        if coverage.overlap(periods,prior):
            raise DomainError(409,"Volunteer already received credit for an overlapping net period")
    return span,periods,net,expected,limit
