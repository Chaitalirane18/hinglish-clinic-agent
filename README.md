# Hinglish Clinic Voice Agent

A voice receptionist for small clinics. A caller speaks **Hinglish** ("kal shaam 5 baje Dr Sharma se appointment chahiye"); the system transcribes it, understands it, checks real availability, and **books, reschedules or cancels** appointments in a database, answering back in voice. Receptionists get a console to watch calls live, a calendar, call history with replay, an admin area and analytics.

> Status: all code, tests, Docker images and the compose stack were built and run end to end on one machine. The **LLM-dependent** numbers (intent/slot accuracy, booking success, LLM latency) are **not measured yet** because no LLM API key was available while building. See [Evaluation](#evaluation) and [Limitations](#honest-limitations).

## Problem statement

Small clinics lose bookings to unanswered phones, and a large share of Indian callers mix Hindi and English in one sentence, often in Roman script. Generic IVRs and English-only voice bots fail on "parso subah 10 bje", "agle somvar", "saadhe 4 baje". Hard requirements for a booking bot are also stricter than for a chatbot: it must never double-book, never confirm a slot it has not checked, and never give medical advice.

## Architecture

```mermaid
flowchart LR
    Caller([Caller / Receptionist browser]) -->|mic audio, REST, STOMP| FE[Frontend<br/>React + nginx]
    FE -->|/api, /ws| BE[Backend<br/>Spring Boot 3, Java 21]
    BE -->|/stt  /agent  /tts| AI[AI service<br/>FastAPI]
    AI -->|faster-whisper| STT[(Whisper small)]
    AI -->|tool calling| LLM[(Anthropic or OpenAI-compatible LLM)]
    AI -->|Piper / pyttsx3| TTS[(TTS)]
    BE --> PG[(PostgreSQL 16<br/>EXCLUDE constraint)]
    BE --> RD[(Redis<br/>120 s slot holds)]
    BE -->|/actuator/prometheus| PR[Prometheus]
    AI -->|/metrics| PR
    PR --> GF[Grafana]
```

One voice turn (all orchestration lives in `VoiceOrchestrator.java`):

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Boot
    participant A as ai-service
    participant D as Postgres / Redis
    B->>S: POST /voice/sessions/{id}/turn (audio)
    S->>A: /stt
    A-->>S: transcript
    loop until the LLM answers in text (max 4 rounds)
        S->>A: /agent (history + user_text + today)
        A-->>S: reply_text or tool_calls
        S->>D: execute tool (availability / book / reschedule / cancel / info)
        S->>S: store TOOL_CALL + TOOL_RESULT events, push over STOMP
    end
    S->>A: /tts
    S-->>B: transcript, reply text + audio, actions[], timings, outcome
```

## ER diagram

```mermaid
erDiagram
    users { uuid id PK
        string email UK
        string password_hash
        string role "ADMIN | RECEPTIONIST"
        string full_name }
    doctors { uuid id PK
        string name
        string specialization
        numeric consultation_fee
        bool active }
    working_hours { uuid id PK
        uuid doctor_id FK
        int day_of_week "1-7"
        time start_time
        time end_time
        int slot_minutes }
    patients { uuid id PK
        string name
        string phone
        string language_pref }
    appointments { uuid id PK
        uuid doctor_id FK
        uuid patient_id FK
        timestamptz starts_at
        timestamptz ends_at
        string status "BOOKED | CANCELLED | COMPLETED | NO_SHOW"
        string source "VOICE | MANUAL"
        text notes }
    call_sessions { uuid id PK
        timestamptz started_at
        timestamptz ended_at
        string outcome
        uuid patient_id FK }
    call_events { uuid id PK
        uuid session_id FK
        int seq
        string kind "USER_TEXT | AGENT_TEXT | TOOL_CALL | TOOL_RESULT"
        jsonb payload
        int stt_ms
        int llm_ms
        int tts_ms }
    doctors ||--o{ working_hours : has
    doctors ||--o{ appointments : sees
    patients ||--o{ appointments : books
    patients ||--o{ call_sessions : "identified in"
    call_sessions ||--o{ call_events : records
```

All tables also carry `created_at` / `updated_at`. `appointments` has `EXCLUDE USING gist (doctor_id WITH =, tstzrange(starts_at, ends_at) WITH &&) WHERE (status = 'BOOKED')`.

## Screenshots

_Placeholders, add real captures to `docs/screenshots/` after running the stack._

| Call Console | Calendar | Call History replay |
|---|---|---|
| ![console](docs/screenshots/console.png) | ![calendar](docs/screenshots/calendar.png) | ![history](docs/screenshots/history.png) |
| **Analytics** | **Admin** | **Grafana** |
| ![analytics](docs/screenshots/analytics.png) | ![admin](docs/screenshots/admin.png) | ![grafana](docs/screenshots/grafana.png) |

## Setup and run

### Docker Compose (one-liner)

```bash
cp .env.example .env      # then set ANTHROPIC_API_KEY (or LLM_PROVIDER=openai + LLM_BASE_URL)
docker compose up -d --build
```

| Service | URL |
|---|---|
| App (nginx + React) | http://localhost:3000 |
| Backend API / Swagger UI | http://localhost:8080/swagger-ui.html |
| AI service | http://localhost:8000/docs |
| Prometheus / Grafana | http://localhost:9090 / http://localhost:3001 (user `admin`, password `GRAFANA_ADMIN_PASSWORD`, dashboard "Clinic Voice Agent") |

Default login: **admin@clinic.local / Admin@123** (seeded by Flyway; change it for anything real).
If a host port is taken, change `*_PORT` in `.env`. Whisper weights download on the first speech request (about 0.5 GB for `small`) into the `hf-cache` volume.

`make up`, `make down`, `make test`, `make smoke`, `make eval`, `make seed` wrap the common tasks.

### Local development

```bash
# 1. infra
docker compose up -d postgres redis
# 2. AI service (Python 3.11)
cd ai-service && python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt && uvicorn app.main:app --reload --port 8000
# 3. backend (JDK 21, Maven)
cd backend && DB_URL=jdbc:postgresql://localhost:5432/clinic DB_USER=clinic DB_PASSWORD=clinic mvn spring-boot:run
# 4. frontend (pnpm)
cd frontend && pnpm install && pnpm dev          # http://localhost:5173, proxies /api and /ws to :8080
```

No JDK locally? The backend tests and build were run in a container, which is also how CI-less verification works:
`docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD/backend":/app -v m2:/root/.m2 -w /app -e TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal maven:3.9-eclipse-temurin-21 mvn -B test`

### Tests

```bash
make test-backend     # JUnit 5 + Testcontainers (needs Docker)
make test-ai          # pytest: Hinglish normaliser, tool schemas, agent endpoint
make test-frontend    # Vitest + React Testing Library (Call Console)
make smoke            # end-to-end against the running compose stack (no LLM key needed)
```

## API overview

All under `/api`, JWT bearer required except login. Full spec: `/v3/api-docs` (the frontend client types are generated from it with `pnpm gen:api`; the checked-in `frontend/openapi.json` is the snapshot used).

| Area | Endpoints |
|---|---|
| Auth / users | `POST /auth/login`, `GET /auth/me`, `GET/POST /users` (ADMIN) |
| Doctors | `GET/POST/PUT /doctors` (writes ADMIN), `GET/PUT /doctors/{id}/working-hours` |
| Availability | `GET /availability?doctorId&date` |
| Appointments | `GET /appointments?date&doctorId&status`, `POST /appointments`, `PUT /appointments/{id}/reschedule`, `DELETE /appointments/{id}` (cancel) |
| Patients | `GET/POST /patients`, `GET /patients/search?phone=` |
| Clinic | `GET /clinic-info?topic=timings\|fees\|location` |
| Voice | `POST /voice/sessions`, `POST /voice/sessions/{id}/turn` (multipart `audio`), `POST /voice/sessions/{id}/end`, `GET /voice/sessions`, `GET /voice/sessions/{id}` |
| Analytics | `GET /analytics/summary` |
| Live | STOMP over WebSocket `/ws` (JWT in the CONNECT `Authorization` header): `/topic/sessions/{id}`, `/topic/appointments` |

Errors are RFC 7807 `application/problem+json`. Conflicts are `409`, business-rule violations `422`, validation `400`.

AI service (internal, not exposed to browsers): `POST /stt`, `POST /agent`, `POST /tts`, `POST /nlu` (evaluation only), `GET /health`, `GET /metrics`.

### Business rules enforced

- No booking in the past, outside a doctor's working-hours window, in the lunch gap, on a closed day, or off the slot grid; a slot may not cross a window's end.
- Only `BOOKED` appointments can be cancelled or rescheduled.
- Booking requires a free slot; a slot held by another caller in the last 120 s is refused.
- Times are stored in UTC; the business timezone is `Asia/Kolkata`.

## Design decisions

**Why Spring Boot + FastAPI, not one service.** Transactions, validation, security, scheduling rules and the audit trail are where Java is strongest, and they must be boring and correct. Speech and LLM work needs the Python ML ecosystem (faster-whisper, Piper, provider SDKs) and has completely different scaling (CPU/GPU bound, model memory). Splitting them lets each scale and deploy separately. The strict contract is: **the AI service never touches the database and only returns tool calls**; the backend executes them with the same services the UI uses, so the voice path cannot bypass any business rule.

**Why a database-level exclusion constraint.** Application checks ("is the slot free?") are racy: two callers can both pass the check. `EXCLUDE USING gist (doctor_id WITH =, tstzrange(starts_at, ends_at) WITH &&) WHERE (status = 'BOOKED')` makes overlapping booked appointments impossible regardless of which code path, bug or future service writes them, and cancelled rows do not block a slot. Building and testing it exposed one real subtlety: two simultaneous inserts of the *same* slot can deadlock inside Postgres's exclusion check and surface as a lock error instead of a constraint violation. The service therefore takes a per-doctor `pg_advisory_xact_lock` so concurrent bookings queue cleanly, and still maps both constraint and concurrency failures to HTTP 409. `BookingConcurrencyTest` fires two parallel HTTP requests and requires exactly one `201` and one `409`.

**Why Redis slot holds.** On a phone call the agent offers a time and the caller takes a few seconds to say yes. Holding that slot for 120 s (`SET NX EX`) stops a second concurrent caller being offered the same slot, which would otherwise end in a rejected confirmation. It is a UX optimisation, not a correctness mechanism: if Redis is down the service fails open (holds are skipped for 10 s) and the database constraint still prevents double booking.

**Why a deterministic date/time normaliser.** LLMs are unreliable at calendar arithmetic ("agle somvar" from a given today). `hinglish_datetime.py` resolves it with plain code and 80+ unit tests. Its result is attached to the user message as a hint **and** used to repair tool arguments if the model emits a phrase like `"kal"`. Conventions are documented in the module (for example "kal" = tomorrow; "5 baje" with no day-part means 17:00 because of clinic hours).

**Other choices.** Enums are `VARCHAR + CHECK` rather than native Postgres enums (simpler JPA mapping, same guarantee). The JWT lives only in browser memory; expiry sends the user back to login. Whisper is prompted with a Roman-script Hinglish sentence so it emits "kal shaam 5 baje" rather than Devanagari. If the AI service fails, the backend answers with a spoken Hinglish apology instead of an error.

**Safety behaviour (prompted, not guaranteed).** The system prompt requires reading back name, doctor, date and time and getting an explicit yes before any write; never confirming a slot without a tool result; never giving medical advice. These are prompt-level rules, so they are only as reliable as the model. See limitations.

## Evaluation

Method (`eval/`):

1. **Intent and slot accuracy**: 100 author-written utterances (`utterances.jsonl`: 40 book, 15 reschedule, 12 cancel, 8 timings, 8 fees, 7 location, 10 unclear) covering relative dates, Roman-script Hinglish, English, and noisy phrasing, scored through `ai-service /nlu` (LLM + normaliser).
2. **Booking success**: 20 scripted multi-turn conversations (14 book, 3 reschedule, 3 cancel). Each user turn is synthesised with the TTS, sent as audio through the real `/turn` endpoint, and success is checked **in the database** (appointment exists / moved / cancelled).
3. **Latency**: p50/p95 for STT, LLM, TTS and total per turn, from the same run.
4. **Whisper `small` vs `medium`**: `compare_whisper.py` writes `eval/RESULTS.md`. `wer.py` scores any real recordings you place in `eval/audio/`.

```bash
python eval/run_eval.py --baseline   # no services needed
python eval/run_eval.py              # needs full stack + LLM key
python eval/compare_whisper.py
```

### Results

| Metric | Value | Status |
|---|---|---|
| Normaliser date/time slots on the 100 utterances (no LLM) | **100 / 100** | measured; but expected values were written by the same author, so this is a self-consistency check, not an independent benchmark |
| Normaliser unit tests | 81 cases | measured |
| Intent accuracy (100 utterances) | `__TBD__` | needs LLM key |
| Slot accuracy | `__TBD__` | needs LLM key |
| Booking success (20 conversations) | `__TBD__` / 20 | needs LLM key + Whisper download |
| STT latency p50 / p95 | `__TBD__` ms | run `make eval` |
| LLM latency p50 / p95 | `__TBD__` ms | run `make eval` |
| TTS latency p50 / p95 | `__TBD__` ms | run `make eval` |
| Total turn latency p50 / p95 | `__TBD__` ms | run `make eval` |
| Whisper small WER / medium WER | `__TBD__` / `__TBD__` | run `compare_whisper.py`, ideally with real recordings |

## Honest limitations

- **LLM-dependent behaviour is unmeasured.** Intent accuracy, booking success and latency were not measured here (no API key available during the build). The placeholders above are intentional; do not quote numbers until you run `make eval`.
- **The evaluation set is small and synthetic.** 100 utterances written by one author, and conversations are rendered by TTS, so STT accuracy on them is optimistic compared with real phone audio (accents, noise, 8 kHz telephony).
- **No telephony.** Audio comes from a browser microphone. Connecting a real phone number (SIP/Twilio) is future work; turns are request/response, not streaming, so latency is the sum of STT + LLM + TTS.
- **TTS voice.** The default Piper voice is English, which reads Roman-script Hinglish with an English accent. A native Hindi voice needs Devanagari input.
- **Safety rules are prompt-enforced.** The read-back and no-medical-advice rules rely on the model following instructions; there is no separate verifier or guardrail model. The backend does enforce all booking rules, and the model cannot write without going through them.
- **Identity is weak.** A caller is identified by name and phone typed/spoken, with no OTP. Reschedule/cancel by phone number resolves the caller's single upcoming appointment; if there are several the agent must ask which.
- **Normaliser scope.** Covers common spoken forms (see its tests). It does not handle "next month", "end of the month", ranges, or Hindi month names.
- **Auth/ops hardening is minimal.** One role check per endpoint, no refresh tokens, no rate limiting, secrets via environment variables, default seeded admin password, plain HTTP in compose.
- **Not verified in this build:** Piper voice download inside the image, Whisper model download and real transcription quality, and every code path that calls an LLM.

## Future work

Streaming STT/LLM/TTS and barge-in; telephony (SIP/Twilio) and 8 kHz noise robustness; a Hindi neural TTS voice; WhatsApp/SMS reminders and no-show prediction; OTP identity check; guardrail/verifier model for the confirm-before-write rule; recorded real-call evaluation set with human-labelled WER; multi-clinic tenancy; Flyway-managed role/permission model.

## Resume bullets

Fill the numbers from `eval/results/latest.md` after running the evaluation.

- Built a Hinglish voice receptionist (Spring Boot 3, FastAPI, React) that books, reschedules and cancels clinic appointments by voice, reaching **`__X__`%** booking success on **20** scripted multi-turn calls and **`__Y__`%** intent / **`__Z__`%** slot accuracy on **100** Hinglish utterances.
- Guaranteed zero double-bookings with a PostgreSQL `EXCLUDE USING gist` constraint plus per-doctor advisory locks and 120 s Redis slot holds; verified with a Testcontainers concurrency test (parallel requests, exactly one `201` and one `409`) and found and fixed a Postgres exclusion-check deadlock along the way.
- Wrote a deterministic Hinglish date/time normaliser ("kal shaam 5 baje", "agle somvar", "15 tareekh") with **81** unit tests, used both to hint the LLM and to repair its tool arguments.
- Delivered p50 **`__A__`** ms / p95 **`__B__`** ms end-to-end voice-turn latency (STT `__a__` / LLM `__b__` / TTS `__c__` ms), instrumented with Micrometer + Prometheus + a provisioned Grafana dashboard; compared Whisper small vs medium (WER `__s__`% vs `__m__`%).
- Shipped with Docker Compose (7 services, healthchecks), GitHub Actions CI, typed React client generated from the OpenAPI spec, and JWT + role-based access control.

## Repository layout

```
backend/      Spring Boot 3, Java 21, Flyway migrations, Testcontainers tests
ai-service/   FastAPI: /stt /agent /tts /nlu, Hinglish normaliser, LLM providers, pytest
frontend/     React 18 + TypeScript + Vite, Tailwind, Headless UI, TanStack Query (pnpm)
eval/         utterances, run_eval.py, compare_whisper.py, wer.py
monitoring/   prometheus.yml, Grafana provisioning + dashboard
scripts/      smoke_test.py
```
