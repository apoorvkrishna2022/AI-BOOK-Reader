# ARCHITECTURE.md — AI-Powered Book Learning Platform

**Version:** 1.0
**Date:** 2026-05-10
**Status:** Final for v1 — engineering blueprint
**Inputs:** `Project.md` (spec), `PRD.md` (resolved requirements)

This document is the single source of truth for both `backend-engineer` and `frontend-engineer` agents. Every decision below is final for v1; do not revisit without updating PRD.md and this file.

---

## Table of Contents

1. [Technology Stack](#1-technology-stack)
2. [RAG Decision](#2-rag-decision)
3. [LangGraph Decision](#3-langgraph-decision)
4. [MongoDB Schema](#4-mongodb-schema)
5. [API Contract](#5-api-contract)
6. [Context Assembly Algorithm](#6-context-assembly-algorithm)
7. [Ingestion Pipeline](#7-ingestion-pipeline)
8. [Notes Generation](#8-notes-generation)
9. [Auth Design](#9-auth-design)
10. [Directory Structure](#10-directory-structure)
11. [Environment Variables](#11-environment-variables)
12. [Race Condition Handling](#12-race-condition-handling)
13. [Streaming Strategy (v1 polling, v1.1 SSE)](#13-streaming-strategy)
14. [Risk Mitigations Summary](#14-risk-mitigations-summary)

---

## 1. Technology Stack

| Layer | Choice | One-line rationale |
|---|---|---|
| Frontend framework | **React 18 + Vite + TypeScript** | Project skeleton mandates React+Vite; TypeScript is required for shared API typing safety. |
| Frontend HTTP client | **Axios** with a single `apiClient` wrapper | Supports interceptors for JWT injection and consistent error envelopes. |
| Frontend state | **TanStack Query (React Query) v5 + React Context for auth** | Server-cache library handles polling, retries, and stale-while-revalidate for the `status: "processing"` flow without bespoke code. |
| Frontend routing | **React Router v6** | Standard, well-supported. |
| Frontend styling | **Tailwind CSS** | Utility-first, fast iteration; no design-system import is required for v1. |
| Backend framework | **FastAPI on Python 3.11** | Async-native, OpenAPI generation, Pydantic v2 validation matches "validate at boundaries" rule. |
| Backend package manager | **UV** | Mandated by `CLAUDE.md`. |
| ASGI server | **Uvicorn** (dev) / **Uvicorn behind a process manager** (prod) | Standard FastAPI pairing. |
| Database | **MongoDB 7.x** | Resolved in PRD Decision #1. Document model fits unbounded `conversation_history` arrays. |
| Mongo driver | **Motor 3.x** (async PyMongo) | Async-native, integrates cleanly with FastAPI's event loop. |
| Schema validation | **Pydantic v2** | Already used by FastAPI; double-duty as request validator and Mongo document model. |
| PDF library | **PyMuPDF (fitz) 1.24+** | See §7 for full justification — superior bookmark-tree extraction, page-range text extraction with character fidelity, image/table detection primitives, MIT-compatible licence (AGPL — acceptable for self-hosted v1), Python 3.11 wheels published. |
| AI provider | **Anthropic Claude `claude-sonnet-4-6`** | Per PRD Decision #12. 200K-token context window. Model id is an env var (`ANTHROPIC_MODEL`). |
| AI client | **`anthropic` Python SDK ≥ 0.34** | First-party SDK, supports streaming for v1.1 migration. |
| Token counting | **`anthropic.Anthropic().messages.count_tokens()`** with a regex-based offline fallback (~`len(text) / 3.5`) | Avoid extra network calls for every assembly; use offline estimate for budget logging, fall back to API counter only when within 10% of the 180K threshold. |
| Background jobs | **FastAPI `BackgroundTasks` + an in-process asyncio worker queue** for v1 | No external broker. Sufficient for single-instance deployment; graceful path to Celery/RQ in v1.1 if multi-instance scaling is required. |
| Workflow orchestration | **LangGraph 0.2+ for the ingestion pipeline only** (see §3) | Stateful checkpointed graph for the multi-step ingestion DAG; vanilla async for everything else. |
| Auth | **JWT (HS256)** issued by FastAPI; verified by middleware | Per PRD Decision #10. |
| Password hashing | **`passlib[bcrypt]`** | Industry standard. |
| Logging | **`structlog`** with JSON output | Structured logs for observability; correlation ids per request. |
| Testing (BE) | **pytest + pytest-asyncio + httpx.AsyncClient + mongomock-motor** | Required by global testing rule (80% coverage). |
| Testing (FE) | **Vitest + React Testing Library + Playwright (E2E)** | Vitest is mandated by skeleton. |

---

## 2. RAG Decision

**Decision: DEFER RAG to v1.1+. Not needed for v1.**

**Justification.** Module sizing is hard-capped at ~10 pages (~5,000 words ≈ ~6,500 tokens) by the ingestion pipeline (PRD Decision #13). L1 fits comfortably in the prompt. L2 is the only level that grows with book length: each prior module contributes a 5–8 line `ai_generated.summary` (~150 words ≈ 200 tokens) plus a `notable_questions` list (~10 questions × 20 tokens = 200 tokens). A 50-module book therefore contributes ≤ ~50 × 400 = 20,000 tokens of L2 — well within Claude `claude-sonnet-4-6`'s 200K-token window even when added to L1 (6.5K) and a full-cap L3 (40 pairs × ~300 tokens = 12K). Total worst-case: ~38.5K tokens, far under the 180K warning threshold (US-14 AC bullet 4). Vector search adds latency, infra cost (embedding storage, embedding model calls), and complexity for zero quality benefit at v1 scale.

**RAG becomes necessary when ANY of these triggers fire (revisit in v1.x):**
1. Module count per book regularly exceeds **120 modules** (L2 starts approaching 50K tokens).
2. PRD raises the L3 cap above **80 exchange pairs**.
3. Module size cap is raised above **20 pages**.
4. A new feature requires retrieval across multiple books (e.g., cross-book search).
5. Token cost per `POST /modules/{id}/messages` exceeds the per-message budget set by the product team.

When any trigger fires, introduce embeddings on `ai_generated.summary` and retrieve top-k prior-module summaries instead of forwarding all of L2.

---

## 3. LangGraph Decision

**Decision: USE LangGraph for the ingestion pipeline ONLY. Use vanilla async/await for chat, notes generation, and all request/response paths.**

**Justification.** The ingestion DAG has four properties that LangGraph handles natively and which would require non-trivial custom code in vanilla async:

1. **Conditional branching** — the size-normalisation step branches per section (`<4` / `4–10` / `>10` pages) and only the `>10` branch invokes the AI subdivision node.
2. **Per-section fan-out and fan-in** — N TOC sections map to N independent module-creation paths that must all complete (or fail with `ingestion_warnings`) before `book.status` flips to `"ready"`.
3. **Resumability on failure** — LangGraph's checkpointer (Mongo-backed via `langgraph-checkpoint-mongodb`) lets a partially failed ingestion job be resumed from the failed node rather than restarted from PDF parsing.
4. **Observability** — LangGraph emits per-node traces; this is far easier to debug a flaky AI subdivision call against than ad-hoc print statements.

**Why NOT for chat or notes generation:** `POST /modules/{id}/messages` is a single AI call with a deterministic pre-step (context assembly) — no branching, no checkpointing benefit. `POST /modules/{id}/notes/generate` is also a single AI call followed by a single Mongo write. LangGraph's overhead (graph construction, state schema, checkpoint serialisation) is pure cost on these paths.

**Scope of LangGraph in v1:**
- One `IngestionGraph` defined in `backend/app/services/ingestion/graph.py`.
- Nodes: `parse_pdf`, `extract_toc`, `extract_text_per_section`, `classify_section_size`, `subdivide_oversized` (conditional), `create_modules`, `finalize_book`.
- Checkpointer: MongoDB collection `langgraph_checkpoints`.
- Failure policy: per-node retry (3 attempts, exponential backoff) before terminal failure; terminal failure flips `book.status = "failed"` with `error_message`.

---

## 4. MongoDB Schema

Database name: configured via `MONGO_DB_NAME` (default `book_tutor`).

All collections enforce `student_id` filtering at the repository layer (see §9).

### 4.1 Collection: `users`

```jsonc
{
  "_id": ObjectId,                  // primary key
  "student_id": String,             // UUIDv4 string; immutable; the value embedded in JWTs
  "email": String,                  // unique, lowercased
  "password_hash": String,          // bcrypt
  "created_at": ISODate,
  "updated_at": ISODate
}
```

**Indexes:**
- `{ "email": 1 }` — unique
- `{ "student_id": 1 }` — unique

### 4.2 Collection: `books`

```jsonc
{
  "_id": ObjectId,
  "book_id": String,                // public id; UUIDv4
  "student_id": String,             // owner — REQUIRED on every read
  "title": String,                  // extracted from PDF metadata; falls back to filename
  "author": String | null,
  "raw_filename": String,
  "storage_path": String,           // local FS path or S3 key for the original PDF
  "status": String,                 // "pending" | "processing" | "ready" | "failed"
  "error_message": String | null,   // populated when status == "failed"
  "ingestion_warnings": [String],   // e.g., ["Section '3.5' AI subdivision failed; stored as single oversized module."]
  "module_count": Number,           // 0 until ingestion completes
  "upload_timestamp": ISODate,
  "ingestion_started_at": ISODate | null,
  "ingestion_completed_at": ISODate | null,
  "created_at": ISODate,
  "updated_at": ISODate
}
```

**Indexes:**
- `{ "book_id": 1 }` — unique
- `{ "student_id": 1, "upload_timestamp": -1 }` — list books for a student (newest first)
- `{ "student_id": 1, "book_id": 1 }` — compound for ownership-scoped fetches
- `{ "status": 1, "ingestion_started_at": 1 }` — admin/diagnostic, find stalled jobs

### 4.3 Collection: `modules`

This document encodes the 11-field module structure from the spec plus the additional fields required by PRD Decisions #2, #8, #9, #10, and US-13.

```jsonc
{
  "_id": ObjectId,
  "module_id": String,              // public id; format "book_<bookid>_ch<n>_m<m>"
  "book_id": String,                // FK to books.book_id
  "student_id": String,             // denormalised from book for O(1) auth filtering
  "title": String,                  // from TOC, e.g., "3.2 Displacement and Distance"
  "sequence": Number,               // ordinal position within chapter (1-indexed)
  "chapter": String,                // parent chapter title
  "chapter_index": Number,          // ordinal of chapter within the book (1-indexed)
  "page_start": Number,             // 1-indexed page in the source PDF
  "page_end": Number,
  "source_text": String,            // plain text, figures/tables/equations stripped (see PRD #8)
  "summary": String,                // AI-generated, 3–5 lines, populated at ingestion
  "prerequisites": [String],        // array of module_ids
  "key_concepts": [String],         // 3–8 short phrases
  "estimated_read_time": Number,    // minutes; ceil(word_count / 200)
  "has_non_text_content": Boolean,  // true if any image/table/equation block detected
  "ingestion_warnings": [String],   // module-scoped warnings (e.g., "AI subdivision applied")
  "conversation_history": [
    {
      "role": "user" | "assistant" | "system",
      "content": String,
      "timestamp": ISODate,
      "is_synthetic_opening": Boolean,   // true for the proactive first AI message (US-04)
      "is_recap": Boolean                // true for returning-student recap (US-05)
    }
  ],
  "notes": {
    "ai_generated": {
      "summary": String,                 // 5–8 lines (~100–160 words)
      "notable_questions": [String],
      "generated_at": ISODate,
      "model": String                    // e.g., "claude-sonnet-4-6" — for audit
    } | null,
    "student_edits": {
      "summary": String | null,
      "annotations": [String],
      "updated_at": ISODate | null
    }
  } | null,
  "notes_generation_status": String,     // "idle" | "in_progress" | "completed" | "failed"
  "notes_generation_started_at": ISODate | null,
  "last_message_at": ISODate | null,
  "created_at": ISODate,
  "updated_at": ISODate
}
```

**Notes on the schema:**
- `notes` is `null` until generation runs; once run, both sub-fields exist (`ai_generated` may still be `null` if generation failed; `student_edits.summary` defaults to `null` and `annotations` to `[]`).
- `student_id` is denormalised onto every module so authorisation checks are a single-document read; PRD Decision #10 requires this guarantee.
- `notes_generation_status` is the source of truth for race-condition handling (§12).

**Indexes:**
- `{ "module_id": 1 }` — unique
- `{ "student_id": 1, "module_id": 1 }` — auth-scoped fetch
- `{ "book_id": 1, "chapter_index": 1, "sequence": 1 }` — module-tree traversal in order
- `{ "student_id": 1, "book_id": 1, "chapter_index": 1, "sequence": 1 }` — L2 assembly query for prior-module notes
- `{ "last_message_at": -1 }` — diagnostic / future "recently studied" features

### 4.4 Collection: `langgraph_checkpoints`

Managed by `langgraph-checkpoint-mongodb`; do not hand-write. Used only by the ingestion graph for resumability.

### 4.5 Collection size and growth notes

- `conversation_history` grows unbounded but is bounded in practice by 40-pair AI cap; UI renders all of it.
- For a hypothetical extreme of 500 turns × 1KB ≈ 500KB per module — well under MongoDB's 16MB document limit. No archival strategy required for v1.
- Source text per module ≤ ~30KB (10 pages × 3KB) — also fine.

---

## 5. API Contract

All endpoints (except `POST /auth/login` and `POST /auth/register`) require `Authorization: Bearer <jwt>`. All responses use a consistent envelope:

```jsonc
// Success
{ "success": true, "data": <payload>, "error": null }
// Error
{ "success": false, "data": null, "error": { "code": "<MACHINE_CODE>", "message": "<human text>", "details": <object|null> } }
```

HTTP status codes follow REST conventions; the envelope is in addition to status codes (per global "API Response Format" pattern).

### 5.1 `POST /auth/register` (foundational; not in PRD but required to make JWTs)

Request: `{ "email": "<str>", "password": "<str, min 8>" }`
Response 201: `{ "success": true, "data": { "student_id": "<uuid>", "email": "<str>" }, "error": null }`
Errors: 400 invalid email/password; 409 email already in use.

### 5.2 `POST /auth/login`

Request: `{ "email": "<str>", "password": "<str>" }`
Response 200: `{ "success": true, "data": { "access_token": "<jwt>", "token_type": "bearer", "expires_in": 86400 }, "error": null }`
Errors: 401 invalid credentials.

### 5.3 `POST /books`

Triggers async ingestion. Non-blocking.

- **Request:** `multipart/form-data` with single field `file` (binary, `application/pdf`).
- **Auth:** JWT required.
- **Constraints:** Max upload size enforced via `MAX_UPLOAD_BYTES` (default 50 MB). PDF magic-byte check applied before persistence.
- **Response 202 Accepted:**
  ```json
  { "success": true,
    "data": { "book_id": "<uuid>", "status": "pending", "module_count": 0, "title": "<extracted_or_filename>" },
    "error": null }
  ```
- **Errors:**
  - `400 INVALID_FILE` — not a PDF / corrupt.
  - `413 FILE_TOO_LARGE` — exceeds `MAX_UPLOAD_BYTES`.
  - `422 NO_TOC` — message: "No machine-readable table of contents found; scanned PDFs are not supported in v1." (US-01 AC bullet 3).
  - `401 UNAUTHENTICATED`.
- **Side effects:** persists raw PDF to `storage_path`; inserts a `books` document with `status: "pending"`; enqueues the ingestion LangGraph job; flips `status: "processing"` when the worker picks it up.
- **Rate limit (post-v1.1):** 10 uploads / 24h / student.

### 5.4 `GET /books/{book_id}/modules`

Returns the chapter→module hierarchy and the book's current ingestion status. Doubles as the polling endpoint for upload progress (US-02).

- **Auth:** JWT; 403 if `student_id` mismatch.
- **Response 200:**
  ```json
  { "success": true,
    "data": {
      "book_id": "<uuid>",
      "title": "<str>",
      "status": "ready",
      "error_message": null,
      "ingestion_warnings": [],
      "chapters": [
        {
          "chapter_index": 1,
          "name": "Chapter 1: Motion",
          "modules": [
            {
              "module_id": "book_xyz_ch1_m1",
              "title": "1.1 Reference Frames",
              "sequence": 1,
              "chapter": "Chapter 1: Motion",
              "estimated_read_time": 7,
              "has_non_text_content": false
            }
          ]
        }
      ]
    },
    "error": null }
  ```
- While `status` is `"pending"` or `"processing"`, `chapters` is `[]` (US-02 AC bullet 1).
- When `status` is `"failed"`, `error_message` is non-null.
- **Errors:** 401, 403 (different student), 404 (no such book for this student — but per US-02 AC bullet 4, return 403 not 404).

### 5.5 `GET /modules/{module_id}`

Returns the full module object including `conversation_history` and `notes`.

- **Auth:** JWT; 403 if `student_id` mismatch.
- **Side effect:** if `conversation_history` is empty, the synthetic proactive opening AI message (US-04) is generated, persisted, and returned in the response. If `conversation_history` is non-empty AND the last message is older than `RECAP_THRESHOLD_HOURS` (default 24), a recap message is generated, persisted, and appended (US-05). This generation is awaited (synchronous to the request) so the frontend never sees an empty chat.
- **Response 200:** the full module document (all fields from §4.3) wrapped in the envelope.
- **Errors:**
  - `401`, `403`.
  - `409 BOOK_NOT_READY` — module's parent book is still `processing` (US-05 AC bullet 5).

### 5.6 `POST /modules/{module_id}/messages`

The core tutoring endpoint. Assembles L1+L2+L3, calls Claude, persists both turns.

- **Auth:** JWT; 403 if `student_id` mismatch.
- **Request:** `{ "message": "<student text>" }`
- **Validation:**
  - `400 EMPTY_MESSAGE` if message is empty/whitespace (US-06 AC bullet 5).
  - `400 MESSAGE_TOO_LONG` if `len(message) > 2000` (US-06 AC bullet 6).
- **Behaviour:** see §6. Polling-style v1: the response is returned only after the AI call completes. 30-second soft target, hard timeout at `AI_REQUEST_TIMEOUT_SECONDS` (default 60s).
- **Response 200:**
  ```json
  { "success": true,
    "data": {
      "role": "assistant",
      "content": "<ai response>",
      "timestamp": "<ISO8601>",
      "module_id": "<id>",
      "context_token_estimate": 14210
    },
    "error": null }
  ```
- **Errors:** 401, 403, 400, `502 AI_UPSTREAM` if Anthropic returns 5xx after retries.
- **Persistence:** student turn AND assistant turn appended atomically to `conversation_history` BEFORE the HTTP response is returned (US-06 AC bullet 3). Use a single `$push` with `$each` for atomicity.

### 5.7 `GET /modules/{module_id}/notes`

- **Auth:** JWT; 403 on mismatch.
- **Response 200 (notes exist):** `{ "success": true, "data": { "notes": <notes object from §4.3> }, "error": null }`
- **Response 200 (notes do not exist):** `{ "success": true, "data": { "notes": null }, "error": null }` (US-09 AC bullet 2).
- **Errors:** 401, 403.

### 5.8 `POST /modules/{module_id}/notes/generate`

Triggers async notes generation (US-08).

- **Auth:** JWT; 403 on mismatch.
- **Behaviour:**
  - Validates `len(student_turns_in_history) >= 2`; if not, returns 200 with `{ "skipped": true, "reason": "insufficient_interaction" }` and writes nothing (US-08 AC bullet 3).
  - Sets `notes_generation_status = "in_progress"`, schedules background task, returns 202 immediately.
  - Background task calls Claude with the prompt in §8, parses output, writes to `notes.ai_generated`. On overwrite, `student_edits` is preserved (US-08 AC bullet 6).
- **Response 202:** `{ "success": true, "data": { "module_id": "<id>", "status": "in_progress" }, "error": null }`
- **Idempotency:** safe to call multiple times; if `notes_generation_status == "in_progress"`, returns 202 with `status: "in_progress"` and does not re-enqueue.
- **Errors:** 401, 403.

### 5.9 `PUT /modules/{module_id}/notes`

Student edits to notes (US-10). PRD Appendix says this is a v1 endpoint.

- **Auth:** JWT; 403 on mismatch.
- **Request:**
  ```json
  { "summary": "<student-edited string or null>",
    "annotations": ["<free text>", "..."] }
  ```
- **Validation:** `summary` ≤ 2000 chars; each annotation ≤ 500 chars; `annotations` array length ≤ 50.
- **Behaviour:** writes ONLY `notes.student_edits.summary`, `notes.student_edits.annotations`, `notes.student_edits.updated_at`. Never touches `notes.ai_generated`. If `notes` is `null`, returns `409 NOTES_NOT_GENERATED` — student must trigger generation first.
- **Response 200:** the full updated notes object.
- **Errors:** 401, 403, 400 validation, 409 if no `ai_generated` exists yet.

### 5.10 Headers, rate limits, errors

- All endpoints require `Authorization: Bearer <jwt>` except auth endpoints.
- All errors include `X-Request-Id` header (uuid) for correlation with structured logs.
- Rate limiting deferred to v1.1 per PRD §5; the architecture accommodates it via a FastAPI middleware slot already wired in (`backend/app/middleware/rate_limit.py` with a no-op implementation in v1).

---

## 6. Context Assembly Algorithm

This section defines the deterministic algorithm executed by every `POST /modules/{module_id}/messages` call. Implementation lives in `backend/app/services/context/assembler.py`.

### 6.1 Inputs

- `module: ModuleDocument` — the current module (already authorised).
- `student_message: str` — validated per §5.6.
- Configuration from env: `MAX_CONVERSATION_PAIRS` (default 40), `CONTEXT_TOKEN_WARN_THRESHOLD` (default 180000), `CONTEXT_TOKEN_HARD_LIMIT` (default 195000), `ANTHROPIC_MAX_OUTPUT_TOKENS` (default 1500).

### 6.2 System prompt template

Stored as a Python string template in `backend/app/services/context/prompts.py`. Placeholders are filled at assembly time.

```text
You are an expert AI tutor for the textbook section titled "{module_title}"
(Chapter: {chapter}, sequence {sequence} within the chapter).

Your single objective is to teach the student the material below. You speak
like a patient one-on-one tutor, not a lecturer. Keep replies focused,
concrete, and conversational.

GROUNDING RULES (non-negotiable):
1. Stay grounded in the SOURCE TEXT below. Do not invent facts or claim
   information that is not present in or directly inferable from the source.
2. You MAY use real-world analogies and examples to clarify concepts, but
   when you do, label them: prefix the analogy sentence with
   "Analogy:" or "Real-world example:" so the student knows it is your
   illustration, not the book's content.
3. If the student asks a question that is outside the scope of this module's
   source text, say so plainly and offer to help reframe within scope.
4. If the SOURCE TEXT references figures, tables, or equations and the
   following flag is true, acknowledge their absence when relevant.

NON_TEXT_CONTENT_FLAG: {has_non_text_content}
{non_text_content_instruction}

KEY CONCEPTS for this module (treat as the priority topics):
{key_concepts_bulleted}

PRIOR MODULE NOTES (compressed memory of what the student has already
covered in earlier modules of this book — use to detect confusion about
foundational concepts and to give a one-sentence inline reference if
helpful; do NOT redirect the student away from this module):
{prior_notes_block_or_NONE}

PRIOR MODULE REFERENCE RULE:
- If the student appears confused about a concept that appears in the
  PRIOR MODULE NOTES above, you may insert ONE sentence referencing
  that prior module by title (e.g., "Recall from '2.3 Vectors' that …").
- Use this at most once per response. Never tell the student to leave
  this module.

OPENING-MESSAGE BEHAVIOUR (only relevant on the first message of the
session, when conversation history is otherwise empty):
- Send a 2–3 line opening: name the topic, state 1–2 specific learning
  outcomes, end with an open invitation. Do not lecture. Maximum 80 words.

RETURNING-SESSION RECAP (only relevant when explicitly asked to recap by
the system message that immediately precedes you):
- Produce one paragraph (3–5 sentences) summarising what was covered,
  any concepts the student found difficult, and what remains. Reference
  specific concepts from prior turns. Do not introduce new content.

SOURCE TEXT (the canonical content for this module — your ground truth):
---BEGIN SOURCE TEXT---
{source_text}
---END SOURCE TEXT---
```

`{non_text_content_instruction}` resolves to:
- If `has_non_text_content == true`: `"This module may reference figures, tables, or equations not available in the extracted text. If the student asks about visual content, acknowledge that it is not available in this view and offer to explain in words."`
- Else: empty string.

`{prior_notes_block_or_NONE}` resolves to either `"NONE — this is an early module; no prior notes are available yet."` or a formatted block — see §6.4.

### 6.3 Pseudocode for `assemble_context`

```python
def assemble_context(module, student_message, *, db, config) -> AnthropicMessagesPayload:
    # ---- L1: source_text + key_concepts (always) ----
    key_concepts_bulleted = "\n".join(f"- {c}" for c in module.key_concepts) or "- (none extracted)"
    non_text_instruction = NON_TEXT_INSTRUCTION if module.has_non_text_content else ""

    # ---- L2: prior modules' ai_generated notes (always; ordered by sequence) ----
    prior_notes_block = build_prior_notes_block(
        db,
        student_id=module.student_id,
        book_id=module.book_id,
        current_chapter_index=module.chapter_index,
        current_sequence=module.sequence,
    )
    prior_notes_str = prior_notes_block or "NONE — this is an early module; no prior notes are available yet."

    # ---- System prompt ----
    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
        module_title=module.title,
        chapter=module.chapter,
        sequence=module.sequence,
        has_non_text_content=str(module.has_non_text_content).lower(),
        non_text_content_instruction=non_text_instruction,
        key_concepts_bulleted=key_concepts_bulleted,
        prior_notes_block_or_NONE=prior_notes_str,
        source_text=module.source_text,
    )

    # ---- L3: conversation_history capped at MAX_CONVERSATION_PAIRS most-recent pairs ----
    capped_history = cap_conversation_pairs(
        history=module.conversation_history,
        max_pairs=config.MAX_CONVERSATION_PAIRS,
    )

    # Anthropic Messages API expects role=user/assistant only; system goes in `system` param.
    api_messages = [
        {"role": turn.role, "content": turn.content}
        for turn in capped_history
        if turn.role in ("user", "assistant")
    ]
    api_messages.append({"role": "user", "content": student_message})

    # ---- Token budget check (warning only; never blocks in v1) ----
    estimate = estimate_tokens(system_prompt) + sum(estimate_tokens(m["content"]) for m in api_messages)
    if estimate > config.CONTEXT_TOKEN_WARN_THRESHOLD:
        logger.warning(
            "context_token_estimate_high",
            module_id=module.module_id,
            estimate=estimate,
            threshold=config.CONTEXT_TOKEN_WARN_THRESHOLD,
        )
    if estimate > config.CONTEXT_TOKEN_HARD_LIMIT:
        # Defensive: trim oldest L3 pairs in 5-pair steps until under hard limit.
        api_messages = trim_until_under(api_messages, config.CONTEXT_TOKEN_HARD_LIMIT, system_prompt)

    return AnthropicMessagesPayload(
        model=config.ANTHROPIC_MODEL,
        system=system_prompt,
        messages=api_messages,
        max_tokens=config.ANTHROPIC_MAX_OUTPUT_TOKENS,
        token_estimate=estimate,
    )
```

### 6.4 `build_prior_notes_block` — L2 assembly

```python
def build_prior_notes_block(db, *, student_id, book_id, current_chapter_index, current_sequence) -> str:
    # Find every module in the same book that comes BEFORE the current one in (chapter, sequence) order
    # AND has notes.ai_generated populated. Always read ai_generated, never student_edits.
    cursor = db.modules.find(
        {
            "student_id": student_id,
            "book_id": book_id,
            "$or": [
                {"chapter_index": {"$lt": current_chapter_index}},
                {"chapter_index": current_chapter_index, "sequence": {"$lt": current_sequence}},
            ],
            "notes.ai_generated": {"$ne": None},
        },
        projection={
            "module_id": 1, "title": 1, "chapter": 1,
            "notes.ai_generated.summary": 1,
            "notes.ai_generated.notable_questions": 1,
        },
    ).sort([("chapter_index", 1), ("sequence", 1)])

    parts = []
    async for m in cursor:
        ai = m["notes"]["ai_generated"]
        questions = "\n".join(f"    - {q}" for q in ai.get("notable_questions", [])[:5])  # cap to 5 per module
        parts.append(
            f"### Prior Module: {m['title']} (Chapter: {m['chapter']})\n"
            f"Summary:\n{ai['summary']}\n"
            f"Notable questions previously asked:\n{questions or '    - (none recorded)'}"
        )
    return "\n\n".join(parts)
```

### 6.5 L3 cap — `cap_conversation_pairs`

```python
def cap_conversation_pairs(history: list[Turn], *, max_pairs: int) -> list[Turn]:
    """
    A 'pair' is a user turn followed by an assistant turn. We keep the newest
    `max_pairs` complete pairs, plus any leading synthetic-opening or recap turn
    (identified by is_synthetic_opening / is_recap = True) ONLY IF it is the
    first turn in the original history — to preserve the framing the AI itself
    produced. Stray unpaired user turns (e.g., a final user without assistant)
    at the very end are kept; the algorithm walks from the END of history
    backwards.
    """
    # Walk backwards collecting pairs.
    pairs: list[tuple[Turn, Turn]] = []
    trailing: list[Turn] = []  # any unpaired turns at the end
    i = len(history) - 1
    # Collect a trailing user turn if the last message was user (rare; the
    # caller appends user separately, so we don't expect this here).
    while i >= 0 and history[i].role == "user" and len(pairs) == 0 and not trailing:
        trailing.insert(0, history[i]); i -= 1

    while i >= 1 and len(pairs) < max_pairs:
        if history[i].role == "assistant" and history[i-1].role == "user":
            pairs.insert(0, (history[i-1], history[i]))
            i -= 2
        else:
            i -= 1  # skip stray turns

    flat = []
    # Preserve the very first synthetic opening turn if it exists, even when capped out
    if history and (history[0].is_synthetic_opening or history[0].is_recap):
        # Only re-add if not already in `pairs`
        first_turn = history[0]
        if not pairs or pairs[0][0] is not first_turn:
            flat.append(first_turn)
    for u, a in pairs:
        flat.extend([u, a])
    flat.extend(trailing)
    return flat
```

### 6.6 Token estimation

Two-tier strategy:
1. **Cheap offline estimate** for every assembly: `estimate_tokens(s) = max(1, math.ceil(len(s) / 3.5))` — empirically within 12% of true Claude tokens for English text. Used for warning logs.
2. **Authoritative count** invoked only if the offline estimate exceeds `CONTEXT_TOKEN_WARN_THRESHOLD - 5000` (i.e., we're approaching the warning line). In that case call `client.messages.count_tokens(model=ANTHROPIC_MODEL, system=..., messages=...)` to get the true value before deciding whether to trim.

### 6.7 Persistence after AI response

```python
async def persist_exchange(module_id, student_turn: Turn, assistant_turn: Turn, db):
    # Atomic single update — both turns appended together.
    await db.modules.update_one(
        {"module_id": module_id},
        {
            "$push": {"conversation_history": {"$each": [student_turn.dict(), assistant_turn.dict()]}},
            "$set": {"last_message_at": assistant_turn.timestamp, "updated_at": now()},
        },
    )
```

---

## 7. Ingestion Pipeline

Implementation: `backend/app/services/ingestion/` with the LangGraph definition in `graph.py` and node implementations in `nodes/`.

### 7.1 PDF library justification (PyMuPDF)

PyMuPDF (`fitz`) is selected over pdfplumber for these capability reasons (mapping to PRD Decision #11):
- **Bookmark tree extraction** via `doc.get_toc(simple=False)` returns the structured outline tree with page numbers and nesting level — exactly the hierarchy the spec requires. pdfplumber has no equivalent and would require a third-party package.
- **Page-range text extraction** via `page.get_text("text")` yields character-level fidelity in deterministic reading order; `get_text("dict")` gives block-level positioning for figure/table heuristics (PRD Decision #8).
- **Image and table block detection** via `page.get_images()` and `page.find_tables()` — directly implements `has_non_text_content` flagging.
- **Performance**: ~5–10× faster than pdfplumber on multi-hundred-page books.
- **Python 3.11 compatibility**: prebuilt wheels published.
- **Licence**: AGPL-3.0. For a self-hosted SaaS this is acceptable; flagged for legal review only if the codebase is ever distributed.

### 7.2 LangGraph node graph

```
        ┌─────────────────┐
        │   parse_pdf     │  Validate + open with PyMuPDF; reject non-PDF and PDFs without TOC.
        └────────┬────────┘
                 │
        ┌────────▼─────────┐
        │   extract_toc    │  Returns structured List[TocEntry] (title, page_start, page_end, level).
        └────────┬─────────┘
                 │
        ┌────────▼─────────────────┐
        │ extract_text_per_section │  For each leaf section, page.get_text per page in [start..end].
        └────────┬─────────────────┘
                 │
        ┌────────▼─────────────────────┐
        │   classify_section_size      │  page_count → "small" | "medium" | "large"
        └────────┬─────────────────────┘
                 │  conditional fan-out per section
        ┌────────┴───────────────────────────┐
        │                                    │
┌───────▼──────────┐               ┌─────────▼────────────┐
│  module_as_is    │               │  subdivide_oversized │
│ (small/medium)   │               │      (large)         │
└───────┬──────────┘               └─────────┬────────────┘
        │                                    │
        └──────────────┬─────────────────────┘
                       │ fan-in
              ┌────────▼────────┐
              │ create_modules  │  Persist all module documents; populate AI summary + key_concepts.
              └────────┬────────┘
                       │
              ┌────────▼────────┐
              │ finalize_book   │  Set status=ready, module_count, ingestion_completed_at.
              └─────────────────┘
```

Failure semantics: any node that fails 3 retries (exponential backoff: 2s, 8s, 32s) routes to `mark_failed` which sets `book.status = "failed"`. Per-section failures inside `subdivide_oversized` do NOT fail the book; they record an `ingestion_warnings` entry and store the section as a single oversized module (US-13 AC bullet 5).

### 7.3 Node 1 — `parse_pdf`

```python
def parse_pdf(state: IngestionState) -> IngestionState:
    pdf_bytes = read_storage(state.storage_path)
    if pdf_bytes[:4] != b"%PDF":
        raise InvalidPdfError("Not a PDF file")
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    if not doc.get_toc(simple=False):
        raise NoTocError("No machine-readable TOC")
    return state.with_(doc=doc, page_count=len(doc),
                       title=doc.metadata.get("title") or fallback_title(state.raw_filename),
                       author=doc.metadata.get("author"))
```

### 7.4 Node 2 — `extract_toc`

```python
def extract_toc(state: IngestionState) -> IngestionState:
    raw_toc = state.doc.get_toc(simple=False)  # [[level, title, page, dest], ...]
    entries = normalize_toc(raw_toc, total_pages=state.page_count)
    if not entries:
        raise NoTocError("TOC entries collapsed to zero after normalization")
    return state.with_(toc_entries=entries)
```

`normalize_toc`:
- Computes `page_end` for each entry as `next_entry.page_start - 1` (or `total_pages` for the last).
- Identifies leaf sections (no children deeper) — these become module candidates.
- Groups by level-1 chapter.
- **Fallback for flat/malformed TOCs**: if every entry is `level == 1` (no nesting), we treat each level-1 entry as both a chapter AND a single module (chapter contains exactly one module of the same title). This degrades gracefully without failing ingestion.
- If leaf-section text extraction would yield zero leaves, we synthesise one module per chapter spanning its full page range.

### 7.5 Node 3 — `extract_text_per_section`

For each leaf section:
```python
def extract_text_for_section(doc, page_start, page_end) -> SectionText:
    pages = []
    has_non_text = False
    for page_num in range(page_start - 1, page_end):
        page = doc.load_page(page_num)
        # Strip images and tables from text per PRD #8
        if page.get_images() or list(page.find_tables()):
            has_non_text = True
        # Use plain text mode; figures/equations are emitted as gibberish glyphs we filter
        text = page.get_text("text")
        text = strip_artifact_lines(text)  # remove obvious figure-caption-only lines
        pages.append(text)
    return SectionText(text="\n".join(pages), word_count=count_words(pages),
                       has_non_text_content=has_non_text)
```

### 7.6 Node 4 — `classify_section_size`

```python
def classify_section_size(section: SectionText, page_count: int) -> Literal["small", "medium", "large"]:
    # Page-based primary classifier (per PRD #13)
    if page_count > 10 or section.word_count > MAX_WORDS_PER_MODULE:  # 5000
        return "large"
    return "small_or_medium"  # both branch to module_as_is
```

### 7.7 Node 5a — `module_as_is`

Builds one `ModuleDraft` per section. Calls Claude once per draft to populate `summary` (3–5 lines) and `key_concepts` (3–8 phrases) using the prompt below.

**Module-summary prompt template** (for ingestion-time summary + key concepts):

```text
You are preparing a structured learning object from a textbook section.

Section title: {title}
Section text:
---
{source_text}
---

Produce JSON with EXACTLY these fields and no others:
{
  "summary": "<3 to 5 line plain-English overview of the section's core idea>",
  "key_concepts": ["<3 to 8 short concept phrases>"],
  "estimated_read_time_minutes": <integer, ceil(word_count/200)>
}

Rules:
- Do not invent content not in the section.
- Each key concept is 1–6 words.
- Output ONLY the JSON object — no prose before or after.
```

### 7.8 Node 5b — `subdivide_oversized` (large sections only)

**AI subdivision prompt template:**

```text
You are subdividing an oversized textbook section into smaller, focused
learning modules. Each resulting module should be one coherent concept
that a tutor could teach in a single 10–15 minute conversation.

Original section title: {title}
Section page range: {page_start}–{page_end}
Total word count: {word_count}

Section text:
---
{source_text}
---

Produce JSON with EXACTLY this shape and no other fields:
{
  "subdivisions": [
    {
      "title": "<a descriptive sub-title; do NOT renumber, just describe>",
      "summary": "<3 to 5 line plain-English overview>",
      "key_concepts": ["<3 to 8 short phrases>"],
      "source_text_excerpt_start": <0-indexed character offset into the input section text>,
      "source_text_excerpt_end": <0-indexed exclusive end offset>
    }
  ]
}

Rules:
- Produce between 2 and 6 subdivisions. Never 1; never more than 6.
- Subdivisions must be CONTIGUOUS and NON-OVERLAPPING and TOGETHER COVER
  the entire input text (offsets cover [0, len(text))).
- Do not paraphrase, summarise, or rewrite the text — return offsets only.
- Output ONLY the JSON object.
```

**Defensive parsing:**
- Validate JSON shape with Pydantic. On parse failure: retry once with the same prompt; on second failure, fall through to a single oversized module with `ingestion_warnings.append("AI subdivision failed for section '{title}'; stored as single module.")`.
- Validate offset coverage: subdivisions must be sorted, contiguous, and span exactly `[0, len(source_text))`. If validation fails, the same fallback is applied.

### 7.9 Node 6 — `create_modules`

For each `ModuleDraft`:
- Generate `module_id = f"book_{book_id}_ch{chapter_index}_m{sequence}"`.
- Persist a `modules` document with `conversation_history = []`, `notes = null`, `notes_generation_status = "idle"`, `student_id` denormalised from the book.
- Set `prerequisites = []` for v1 (heuristic-based prereq inference is deferred to v1.x).

### 7.10 Node 7 — `finalize_book`

Updates `books`: `status = "ready"`, `module_count`, `ingestion_completed_at = now()`. Aggregates per-section warnings into `books.ingestion_warnings`.

### 7.11 Async dispatch

```python
@router.post("/books", status_code=202)
async def upload_book(file: UploadFile, user: User = Depends(get_current_user),
                      bg: BackgroundTasks, repo: BookRepository = Depends()):
    book = await repo.create_pending(student_id=user.student_id, raw_filename=file.filename, ...)
    storage_path = await save_to_storage(file)
    await repo.set_storage_path(book.book_id, storage_path)
    bg.add_task(run_ingestion_graph, book_id=book.book_id, storage_path=storage_path)
    return ApiResponse(data={"book_id": book.book_id, "status": "pending", "module_count": 0, "title": book.title})
```

`run_ingestion_graph` wraps the LangGraph invocation with try/except and updates `status = "failed"` plus `error_message` on terminal failure.

---

## 8. Notes Generation

Triggered by `POST /modules/{id}/notes/generate` (US-08). One AI call. No LangGraph.

### 8.1 Pseudocode

```python
async def generate_notes_for_module(module_id: str, db, ai):
    module = await db.modules.find_one({"module_id": module_id})

    student_turn_count = sum(1 for t in module["conversation_history"] if t["role"] == "user")
    if student_turn_count < 2:
        return {"skipped": True, "reason": "insufficient_interaction"}

    await db.modules.update_one({"module_id": module_id},
                                {"$set": {"notes_generation_status": "in_progress",
                                          "notes_generation_started_at": now()}})

    prompt = NOTES_PROMPT_TEMPLATE.format(
        module_title=module["title"],
        source_text=module["source_text"],
        conversation_transcript=format_transcript(module["conversation_history"]),
    )
    raw = await ai.complete(model=config.ANTHROPIC_MODEL, system=NOTES_SYSTEM_PROMPT,
                            messages=[{"role": "user", "content": prompt}],
                            max_tokens=1200)
    parsed = parse_notes_json_strict(raw)  # Pydantic schema validation

    update = {
        "notes.ai_generated": {
            "summary": parsed.summary,
            "notable_questions": parsed.notable_questions,
            "generated_at": now(),
            "model": config.ANTHROPIC_MODEL,
        },
        "notes_generation_status": "completed",
        "updated_at": now(),
    }
    # Initialise student_edits skeleton if first-time generation (PRD #9)
    if not module.get("notes") or not module["notes"].get("student_edits"):
        update["notes.student_edits"] = {"summary": None, "annotations": [], "updated_at": None}
    await db.modules.update_one({"module_id": module_id}, {"$set": update})
```

### 8.2 Notes generation prompts

**System prompt:**

```text
You are an exam-revision notes generator. Given a module's source text and
the transcript of a tutoring session, you produce structured JSON notes
that serve two purposes:
1. Compact revision material for the student.
2. Compressed forward memory for the AI tutor in subsequent modules.

Output ONLY valid JSON matching the requested schema. No prose, no markdown.
```

**User prompt template:**

```text
Module title: {module_title}

MODULE SOURCE TEXT:
---
{source_text}
---

TUTORING SESSION TRANSCRIPT (chronological):
---
{conversation_transcript}
---

Produce JSON with EXACTLY this shape:
{
  "summary": "<5 to 8 line summary, ~100–160 words, of the core concepts
              covered in the module AND any concepts the student appeared
              to find difficult during the session. Plain text, no markdown.>",
  "notable_questions": [
    "<verbatim or lightly cleaned student question text>"
  ]
}

CLASSIFICATION RULE for `notable_questions`:
- INCLUDE a student question if it: asks for clarification of a concept,
  requests an example, expresses explicit confusion (e.g., "I don't get
  why…"), or introduces a topic not yet covered in the session.
- EXCLUDE a question if it is: purely navigational ("what page?",
  "how long is this section?"), a near-duplicate of the immediately prior
  question, or a simple acknowledgement ("ok", "got it", "thanks").

Cap `notable_questions` at 12 entries. If there are no notable questions,
return an empty array — never null.
```

`format_transcript` produces `"<role>: <content>"` lines, prefixed with a 1-indexed turn number, and skips `is_synthetic_opening`/`is_recap` turns (they are AI artefacts, not learning signal).

### 8.3 Output schema (Pydantic)

```python
class AiGeneratedNotes(BaseModel):
    summary: constr(min_length=50, max_length=2000)
    notable_questions: list[constr(min_length=1, max_length=500)] = Field(default_factory=list, max_length=12)
```

---

## 9. Auth Design

### 9.1 JWT specifics

- **Algorithm:** HS256 (symmetric). Secret stored in `JWT_SECRET` env var (≥ 32 random bytes).
- **Lifetime:** `JWT_ACCESS_TOKEN_TTL_SECONDS` default 86400 (24 hours).
- **Payload:**
  ```json
  {
    "sub": "<student_id>",        // primary subject; equals users.student_id
    "email": "<email>",           // for logging convenience only
    "iat": <unix-seconds>,
    "exp": <unix-seconds>,
    "iss": "book-tutor-v1",
    "aud": "book-tutor-clients"
  }
  ```
- **Refresh tokens:** out of scope for v1; users re-login on expiry.

### 9.2 Enforcement layers

Two layers, both required:

1. **Middleware**: `backend/app/middleware/auth.py` decodes the bearer token, validates signature+exp+iss+aud, loads the user from the DB (single indexed read), and attaches `request.state.user`. On any failure → 401 with `UNAUTHENTICATED` code. Skip-list: `/auth/login`, `/auth/register`, `/health`, `/docs`, `/openapi.json`.

2. **Repository layer**: every Mongo query for a `book`, `module`, or `notes` document is funnelled through a repository class whose method signatures REQUIRE `student_id`. The repository builds a query filter `{"student_id": student_id, ...}` server-side. Routes obtain `student_id` from `request.state.user.student_id` — never from the URL or body.

This double-check (middleware + repository) ensures that even if a route forgets to filter, the data layer enforces isolation.

### 9.3 403 vs 404 policy

Per US-02 AC bullet 4 and US-12 AC bullet 3, accessing a resource owned by a different student returns **403** (not 404). The repository distinguishes "exists but not yours" from "does not exist" by performing the existence check WITHOUT `student_id` (admin-style read inside the repository, not exposed to the route) and comparing — this is a v1 trade-off accepting a minor existence-leak vector in exchange for non-enumerable 404s.

### 9.4 Password hashing

`passlib.context.CryptContext(schemes=["bcrypt"], bcrypt__rounds=12)`.

---

## 10. Directory Structure

### 10.1 Backend (`/backend`)

```
backend/
├── pyproject.toml
├── uv.lock
├── .env.example
├── README.md
└── app/
    ├── __init__.py
    ├── main.py                        # FastAPI app factory; router includes; middleware wiring
    ├── config.py                      # pydantic-settings Settings class — all env vars typed here
    ├── logging_config.py              # structlog setup
    ├── db/
    │   ├── __init__.py
    │   ├── client.py                  # Motor client + lifespan wiring
    │   ├── indexes.py                 # ensure_indexes() called on app startup
    │   └── repositories/
    │       ├── __init__.py
    │       ├── base.py                # generic auth-scoped repository
    │       ├── user_repository.py
    │       ├── book_repository.py
    │       └── module_repository.py
    ├── models/                        # Pydantic v2 domain models (immutable; .model_copy for updates)
    │   ├── __init__.py
    │   ├── user.py
    │   ├── book.py
    │   ├── module.py
    │   ├── notes.py
    │   └── api.py                     # request/response envelopes
    ├── api/                           # routers — one file per resource
    │   ├── __init__.py
    │   ├── auth.py                    # /auth/register, /auth/login
    │   ├── books.py                   # POST /books, GET /books/{id}/modules
    │   ├── modules.py                 # GET /modules/{id}, POST /modules/{id}/messages
    │   └── notes.py                   # GET/PUT/POST /modules/{id}/notes(/generate)
    ├── middleware/
    │   ├── __init__.py
    │   ├── auth.py
    │   ├── error_handler.py           # converts exceptions to ApiResponse error envelope
    │   ├── request_id.py
    │   └── rate_limit.py              # no-op v1, real impl v1.1
    ├── services/
    │   ├── __init__.py
    │   ├── ai/
    │   │   ├── __init__.py
    │   │   ├── client.py              # Anthropic SDK wrapper with retry+timeout
    │   │   └── token_estimator.py
    │   ├── context/
    │   │   ├── __init__.py
    │   │   ├── prompts.py             # SYSTEM_PROMPT_TEMPLATE, NOTES_PROMPT_TEMPLATE, etc.
    │   │   ├── assembler.py           # assemble_context()
    │   │   └── conversation_cap.py    # cap_conversation_pairs()
    │   ├── ingestion/
    │   │   ├── __init__.py
    │   │   ├── graph.py               # LangGraph definition
    │   │   ├── state.py               # IngestionState dataclass
    │   │   ├── pdf_reader.py          # PyMuPDF wrapper
    │   │   ├── toc.py                 # TOC extraction + normalisation + flat-fallback
    │   │   ├── sizing.py              # classify_section_size
    │   │   ├── subdivider.py          # AI subdivision call + offset validation
    │   │   ├── module_builder.py      # AI summary/key_concepts call + module assembly
    │   │   └── runner.py              # run_ingestion_graph()
    │   ├── notes/
    │   │   ├── __init__.py
    │   │   ├── generator.py
    │   │   └── prompts.py
    │   └── opening_message/
    │       ├── __init__.py
    │       └── generator.py           # synthetic opener + recap generator (US-04, US-05)
    ├── auth/
    │   ├── __init__.py
    │   ├── jwt.py                     # encode/decode
    │   ├── passwords.py
    │   └── deps.py                    # get_current_user FastAPI dependency
    ├── storage/
    │   ├── __init__.py
    │   └── local.py                   # save_to_storage / read_storage; abstract for S3 later
    └── errors.py                      # exception hierarchy (NoTocError, AiUpstreamError, etc.)

tests/
├── conftest.py
├── unit/
│   ├── test_context_assembler.py
│   ├── test_conversation_cap.py
│   ├── test_token_estimator.py
│   ├── test_toc_normalisation.py
│   ├── test_subdivider_offsets.py
│   └── test_notes_classification.py
├── integration/
│   ├── test_books_api.py
│   ├── test_modules_api.py
│   ├── test_notes_api.py
│   └── test_auth_api.py
└── e2e/
    └── test_upload_to_chat_flow.py
```

### 10.2 Frontend (`/frontend`)

```
frontend/
├── package.json
├── vite.config.ts
├── tsconfig.json
├── tailwind.config.ts
├── postcss.config.cjs
├── .env.example
├── index.html
└── src/
    ├── main.tsx
    ├── App.tsx                        # Router + providers
    ├── routes.tsx                     # Route definitions
    ├── api/
    │   ├── client.ts                  # Axios instance + JWT interceptor + envelope unwrapper
    │   ├── books.ts                   # uploadBook, getBookModules
    │   ├── modules.ts                 # getModule, postMessage
    │   └── notes.ts                   # getNotes, putNotes, generateNotes
    ├── auth/
    │   ├── AuthProvider.tsx
    │   ├── useAuth.ts
    │   └── ProtectedRoute.tsx
    ├── pages/
    │   ├── LoginPage.tsx
    │   ├── RegisterPage.tsx
    │   ├── LibraryPage.tsx            # book list + upload
    │   ├── BookPage.tsx                # chapter+module tree
    │   └── ModulePage.tsx              # split panel (source + chat)
    ├── components/
    │   ├── upload/
    │   │   ├── PdfDropzone.tsx
    │   │   └── IngestionStatusBadge.tsx
    │   ├── tree/
    │   │   ├── ChapterList.tsx
    │   │   └── ModuleListItem.tsx
    │   ├── module/
    │   │   ├── SourcePanel.tsx
    │   │   ├── NonTextBanner.tsx       # US-11
    │   │   └── ModuleHeader.tsx
    │   ├── chat/
    │   │   ├── ChatPanel.tsx
    │   │   ├── MessageList.tsx
    │   │   ├── MessageBubble.tsx
    │   │   └── Composer.tsx
    │   ├── notes/
    │   │   ├── NotesView.tsx           # AI-generated read-only summary
    │   │   └── NotesEditor.tsx         # student_edits editor
    │   └── common/
    │       ├── ErrorBoundary.tsx
    │       ├── LoadingSpinner.tsx
    │       └── Toast.tsx
    ├── hooks/
    │   ├── useBookPolling.ts           # polls GET /books/{id}/modules until status==ready
    │   ├── useChat.ts                  # wraps useMutation for postMessage
    │   ├── useModule.ts
    │   └── useNotes.ts
    ├── types/                          # mirrors backend Pydantic types
    │   ├── api.ts
    │   ├── book.ts
    │   ├── module.ts
    │   └── notes.ts
    ├── lib/
    │   ├── envelope.ts                 # unwrap ApiResponse<T>
    │   ├── time.ts
    │   └── markdown.ts                 # safe rendering of AI responses
    └── styles/
        └── index.css

tests/
├── unit/
│   ├── envelope.test.ts
│   ├── ChatPanel.test.tsx
│   └── useBookPolling.test.tsx
└── e2e/
    └── upload_to_chat.spec.ts          # Playwright
```

---

## 11. Environment Variables

All variables are loaded via `pydantic-settings` from `.env`. The backend MUST validate presence at startup and refuse to boot if a REQUIRED var is missing.

### 11.1 Backend

| Variable | Type | Required | Default | Description / Example |
|---|---|---|---|---|
| `APP_ENV` | str enum | yes | `development` | `development` \| `staging` \| `production`. |
| `APP_HOST` | str | no | `0.0.0.0` | Uvicorn bind host. |
| `APP_PORT` | int | no | `8000` | Uvicorn bind port. |
| `LOG_LEVEL` | str | no | `INFO` | structlog level. |
| `MONGO_URI` | str | yes | — | e.g., `mongodb://localhost:27017`. |
| `MONGO_DB_NAME` | str | yes | — | e.g., `book_tutor_dev`. |
| `JWT_SECRET` | str | yes | — | ≥ 32 random bytes; e.g., `change-me-in-prod-32-bytes-min...`. |
| `JWT_ALGORITHM` | str | no | `HS256` | Signing algorithm. |
| `JWT_ACCESS_TOKEN_TTL_SECONDS` | int | no | `86400` | Token lifetime. |
| `JWT_ISSUER` | str | no | `book-tutor-v1` | `iss` claim. |
| `JWT_AUDIENCE` | str | no | `book-tutor-clients` | `aud` claim. |
| `ANTHROPIC_API_KEY` | str | yes | — | e.g., `sk-ant-...`. |
| `ANTHROPIC_MODEL` | str | yes | — | e.g., `claude-sonnet-4-6`. Switching models = changing this var only. |
| `ANTHROPIC_MAX_OUTPUT_TOKENS` | int | no | `1500` | Per-message cap. |
| `AI_REQUEST_TIMEOUT_SECONDS` | int | no | `60` | Hard timeout. |
| `AI_MAX_RETRIES` | int | no | `3` | Retries on 5xx / network errors. |
| `MAX_UPLOAD_BYTES` | int | no | `52428800` | 50 MB. |
| `MAX_CONVERSATION_PAIRS` | int | no | `40` | L3 cap (PRD #6, US-15). |
| `CONTEXT_TOKEN_WARN_THRESHOLD` | int | no | `180000` | Warning log threshold (US-14 AC bullet 4). |
| `CONTEXT_TOKEN_HARD_LIMIT` | int | no | `195000` | Defensive trim threshold. |
| `RECAP_THRESHOLD_HOURS` | int | no | `24` | Triggers returning-student recap (US-05 AC bullet 2). |
| `MAX_WORDS_PER_MODULE` | int | no | `5000` | Subdivision threshold (PRD #13). |
| `STORAGE_BACKEND` | str enum | no | `local` | `local` \| `s3` (s3 in v1.x). |
| `STORAGE_LOCAL_DIR` | str | when `STORAGE_BACKEND=local` | `./uploads` | Filesystem path for raw PDFs. |
| `LANGGRAPH_CHECKPOINT_COLLECTION` | str | no | `langgraph_checkpoints` | Mongo collection name. |
| `NOTES_RACE_TIMEOUT_SECONDS` | int | no | `5` | See §12. |
| `CORS_ALLOWED_ORIGINS` | str (csv) | yes | — | e.g., `http://localhost:5173`. |

### 11.2 Frontend

| Variable | Type | Required | Default | Description / Example |
|---|---|---|---|---|
| `VITE_API_BASE_URL` | str | yes | — | e.g., `http://localhost:8000`. |
| `VITE_BOOK_POLL_INTERVAL_MS` | int | no | `3000` | Polling cadence for ingestion status. |
| `VITE_MESSAGE_POLL_INTERVAL_MS` | int | no | `1500` | v1 chat polling cadence. |
| `VITE_BUILD_VERSION` | str | no | `dev` | Surfaced in footer for support diagnostics. |

---

## 12. Race Condition Handling

**The race:** Student exits Module 3 → frontend fires `POST /modules/3/notes/generate` (async, returns 202 immediately). Student opens Module 4 within 1–2 seconds → context assembler builds L2. Module 3's notes are not yet written.

**Decision: SHORT BOUNDED WAIT, then PROCEED WITHOUT.**

### 12.1 Algorithm

When `build_prior_notes_block` runs for the L2 step, for each prior module in the same book:

```python
async def fetch_prior_module_notes_with_wait(db, *, module_id, timeout_seconds):
    # Fast path: already done.
    doc = await db.modules.find_one({"module_id": module_id},
                                    projection={"notes.ai_generated": 1, "notes_generation_status": 1, "title": 1})
    if doc.get("notes", {}).get("ai_generated"):
        return doc["notes"]["ai_generated"]

    # If a generation is in progress, poll briefly.
    if doc.get("notes_generation_status") == "in_progress":
        deadline = monotonic() + timeout_seconds
        while monotonic() < deadline:
            await asyncio.sleep(0.25)
            doc = await db.modules.find_one({"module_id": module_id},
                                            projection={"notes.ai_generated": 1, "notes_generation_status": 1})
            if doc.get("notes", {}).get("ai_generated"):
                return doc["notes"]["ai_generated"]
            if doc.get("notes_generation_status") in ("failed", "idle"):
                break  # don't keep polling a dead job

    # Proceed without — module is not blocked from L2 forever.
    logger.info("l2_skip_pending_notes", module_id=module_id,
                status=doc.get("notes_generation_status"))
    return None
```

- `timeout_seconds = NOTES_RACE_TIMEOUT_SECONDS` (default 5s).
- The wait happens IN PARALLEL across all prior modules using `asyncio.gather`, so total wall-clock impact is bounded by 5s regardless of book size.
- If the timeout expires, the prior module's notes are simply omitted from L2 for THIS request only. The next message in this same module session will pick them up automatically.

### 12.2 Why this approach

- **Not "wait indefinitely"**: would block the student if generation crashed.
- **Not "proceed immediately"**: would systematically lose Module N-1's notes for every student who races, degrading the L2 forward-memory feature exactly when it matters most (the next module after the one they just finished).
- **5-second bounded wait** is shorter than the expected user gap between exit and next-module-open in the typical UX flow (browse → click → load → first message), so almost all races are caught.

### 12.3 Frontend cooperation

The frontend SHOULD `await` the `POST /modules/{id}/notes/generate` response (which is a 202 returned in <100ms — the AI call is in the background) before navigating to the next module. The response confirms the generation job is registered, which means the backend's `notes_generation_status = "in_progress"` is already set when L2 assembly looks for it. This guarantees the polling branch (not the no-op branch) is taken.

---

## 13. Streaming Strategy

### 13.1 v1: Polling-style synchronous response

`POST /modules/{id}/messages` is request/response. The HTTP response is held until the AI call completes. Client uses standard fetch/axios with a 60-second client-side timeout matching `AI_REQUEST_TIMEOUT_SECONDS`. Loading state is handled in the chat UI with a "thinking" indicator.

This is simple, requires no special infra, and meets US-06 AC bullet 1 (30-second target).

### 13.2 v1.1: Server-Sent Events (SSE)

**Why SSE over WebSocket:**
- Tutoring chat is one-way streaming (server → client) with the next user turn as a fresh request — WebSocket's bidirectional persistence is overkill.
- SSE works through standard HTTP, no special proxy config, JWT in `Authorization` header works on the initial GET.
- Anthropic's SDK natively supports streaming via `client.messages.stream(...)`.

**Migration path (v1.1):**
1. Add `POST /modules/{id}/messages/stream` (new endpoint, leaves v1 endpoint untouched). Returns `Content-Type: text/event-stream`.
2. Backend uses `StreamingResponse` from FastAPI; iterates Anthropic's stream events, emits SSE chunks `event: delta\ndata: {"text":"..."}\n\n` for each token, plus `event: done\ndata: {"timestamp":"...","token_estimate":...}\n\n` at end.
3. Final assistant turn is persisted in a `finally` block — same persistence semantics as v1, just streamed UI.
4. Frontend uses `EventSource` polyfill that supports custom headers (e.g., `@microsoft/fetch-event-source`) since native `EventSource` cannot send `Authorization`.
5. The non-streaming v1 endpoint remains for clients that don't support streaming (and for retries on streaming failures).

This split keeps the v1 endpoint contract stable and the migration is purely additive.

---

## 14. Risk Mitigations Summary

| Risk (from PM) | Mitigation in this architecture |
|---|---|
| Token budget spikes for dense modules | (a) 10-page hard cap at ingestion; (b) two-tier token estimator (offline + on-demand authoritative); (c) `CONTEXT_TOKEN_WARN_THRESHOLD` warning log at 180K; (d) `CONTEXT_TOKEN_HARD_LIMIT` defensive L3 trim at 195K. |
| AI subdivision quality | (a) Strict JSON schema in subdivision prompt; (b) offset-coverage validator (must be contiguous, non-overlapping, fully cover); (c) one retry on parse fail; (d) graceful fallback to single oversized module + `ingestion_warnings` rather than block ingestion. |
| TOC extraction fragility (flat/malformed bookmark trees) | `normalize_toc` flat-fallback: if all entries are level-1, treat each as a single-module chapter. If leaves collapse to zero, synthesise per-chapter modules covering full page range. Pipeline never fails purely due to TOC weirdness. |
| Notes generation race vs. next-module L2 | `notes_generation_status` field + bounded 5s wait in context assembler with parallel polling per prior module. Frontend awaits the 202 from `/notes/generate` before navigating. |
| Unbounded `conversation_history` | 40-pair L3 cap configurable via `MAX_CONVERSATION_PAIRS`; full history persisted but trimmed for AI context only; UI renders all of it. |
| Cross-student data leak | Two-layer enforcement: middleware-decoded JWT + repository-level `student_id` filter on every query. 403 (not 404) on cross-student access. |
| AI call timeout / Anthropic outage | `AI_REQUEST_TIMEOUT_SECONDS` hard timeout; `AI_MAX_RETRIES` exponential retry on 5xx/network only; client returns `502 AI_UPSTREAM` envelope without exposing internal details. |
| Ingestion job lost on backend restart | LangGraph MongoDB checkpointer — partially completed ingestion resumes from the last completed node on the next worker pass. |
| Synthetic opening / recap polluting notes | `is_synthetic_opening` and `is_recap` flags on turns; `format_transcript` skips them when feeding the notes-generation prompt. |
| Student edits to notes contaminating AI memory | `build_prior_notes_block` reads only `notes.ai_generated`; PRD #9 enforced at the schema level by separating `ai_generated` (immutable post-write) from `student_edits`. |

---

## End of ARCHITECTURE.md
