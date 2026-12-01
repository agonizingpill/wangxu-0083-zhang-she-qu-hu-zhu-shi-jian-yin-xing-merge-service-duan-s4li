"""Net service coverage: overlapping pauses are deducted once."""
from datetime import datetime
from typing import Iterable, Sequence

ISO = "%Y-%m-%dT%H:%M:%S%z"
Interval = tuple[datetime, datetime]


def restore(value: Sequence[Sequence[str]]) -> list[Interval]:
    return [(datetime.fromisoformat(started), datetime.fromisoformat(ended)) for started, ended in value]


def merge(intervals: Iterable[Interval]) -> list[Interval]:
    merged: list[Interval] = []
    for started, ended in sorted(intervals):
        if merged and started <= merged[-1][1]:
            if ended > merged[-1][1]:
                merged[-1] = (merged[-1][0], ended)
        else:
            merged.append((started, ended))
    return merged


def subtract(base: Interval, blocks: Iterable[Interval]) -> list[Interval]:
    remaining = [base]
    for block_start, block_end in merge(blocks):
        current = []
        for started, ended in remaining:
            if block_end <= started or block_start >= ended:
                current.append((started, ended))
                continue
            if started < block_start:
                current.append((started, block_start))
            if block_end < ended:
                current.append((block_end, ended))
        remaining = current
    return remaining


def net(span, pauses) -> list[Interval]:
    return subtract(
        (span["started_at"], span["ended_at"]),
        [(pause["started_at"], pause["ended_at"]) for pause in pauses],
    )


def minutes(intervals: Iterable[Interval]) -> int:
    return sum(int((ended - started).total_seconds()) // 60 for started, ended in intervals)


def overlap(left: Iterable[Interval], right: Iterable[Interval]) -> bool:
    for left_start, left_end in left:
        for right_start, right_end in right:
            if max(left_start, right_start) < min(left_end, right_end):
                return True
    return False


def render(intervals: Iterable[Interval]) -> list[list[str]]:
    return [[started.strftime(ISO), ended.strftime(ISO)] for started, ended in intervals]
