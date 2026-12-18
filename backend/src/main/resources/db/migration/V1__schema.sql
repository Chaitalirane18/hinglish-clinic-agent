CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Enums are VARCHAR + CHECK (simple to map with JPA, same guarantees as native ENUM types)
CREATE TABLE users (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email         VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(100) NOT NULL,
    role          VARCHAR(20)  NOT NULL CHECK (role IN ('ADMIN', 'RECEPTIONIST')),
    full_name     VARCHAR(255) NOT NULL,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE doctors (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name             VARCHAR(255)   NOT NULL,
    specialization   VARCHAR(255)   NOT NULL,
    consultation_fee NUMERIC(10, 2) NOT NULL DEFAULT 0,
    active           BOOLEAN        NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ    NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ    NOT NULL DEFAULT now()
);

CREATE TABLE working_hours (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    doctor_id    UUID        NOT NULL REFERENCES doctors (id) ON DELETE CASCADE,
    day_of_week  INTEGER     NOT NULL CHECK (day_of_week BETWEEN 1 AND 7),
    start_time   TIME        NOT NULL,
    end_time     TIME        NOT NULL,
    slot_minutes INTEGER     NOT NULL DEFAULT 30 CHECK (slot_minutes > 0),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (start_time < end_time)
);

CREATE TABLE patients (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name          VARCHAR(255) NOT NULL,
    phone         VARCHAR(20)  NOT NULL,
    language_pref VARCHAR(20)  NOT NULL DEFAULT 'hinglish',
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX idx_patients_phone ON patients (phone);

CREATE TABLE appointments (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    doctor_id  UUID        NOT NULL REFERENCES doctors (id),
    patient_id UUID        NOT NULL REFERENCES patients (id),
    starts_at  TIMESTAMPTZ NOT NULL,
    ends_at    TIMESTAMPTZ NOT NULL,
    status     VARCHAR(20) NOT NULL CHECK (status IN ('BOOKED', 'CANCELLED', 'COMPLETED', 'NO_SHOW')),
    source     VARCHAR(20) NOT NULL CHECK (source IN ('VOICE', 'MANUAL')),
    notes      TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (starts_at < ends_at),
    -- No double booking, enforced by the database itself (race-free).
    CONSTRAINT no_double_booking EXCLUDE USING gist (
        doctor_id WITH =,
        tstzrange(starts_at, ends_at) WITH &&
    ) WHERE (status = 'BOOKED')
);
CREATE INDEX idx_appointments_doctor_starts ON appointments (doctor_id, starts_at);

CREATE TABLE call_sessions (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at   TIMESTAMPTZ,
    outcome    VARCHAR(20) CHECK (outcome IN ('BOOKED', 'RESCHEDULED', 'CANCELLED', 'INFO_ONLY', 'FAILED')),
    patient_id UUID REFERENCES patients (id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE call_events (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID        NOT NULL REFERENCES call_sessions (id) ON DELETE CASCADE,
    seq        INTEGER     NOT NULL,
    kind       VARCHAR(20) NOT NULL CHECK (kind IN ('USER_TEXT', 'AGENT_TEXT', 'TOOL_CALL', 'TOOL_RESULT')),
    payload    JSONB       NOT NULL DEFAULT '{}'::jsonb,
    stt_ms     INTEGER,
    llm_ms     INTEGER,
    tts_ms     INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_call_events_session_seq ON call_events (session_id, seq);
