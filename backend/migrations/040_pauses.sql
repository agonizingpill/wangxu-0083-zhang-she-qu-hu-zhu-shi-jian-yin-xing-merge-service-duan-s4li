CREATE TABLE span_pauses (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    span text NOT NULL REFERENCES service_spans(code),
    started_at timestamptz NOT NULL,
    ended_at timestamptz NOT NULL,
    claimed_by text NOT NULL,
    claimed_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(span,started_at,ended_at),
    CHECK(ended_at > started_at)
);
CREATE INDEX span_pauses_span ON span_pauses(span);

ALTER TABLE statement_lines ADD COLUMN net_minutes integer;
ALTER TABLE statement_lines ADD COLUMN net_periods jsonb;
