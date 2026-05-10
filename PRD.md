# Product Requirements Document — AI-Powered Book Learning Platform
**Version:** 1.0  
**Date:** 2026-05-10  
**Status:** Finalized for v1

---

## Table of Contents

1. [Resolved Design Decisions](#resolved-design-decisions)
2. [User Stories](#user-stories)
3. [Acceptance Criteria](#acceptance-criteria)
4. [Feature Backlog (v1 only)](#feature-backlog-v1-only)
5. [Out of Scope (confirmed)](#out-of-scope-confirmed)

---

## 1. Resolved Design Decisions

All open questions from `Project.md` are resolved below. These decisions are final for v1 and must not be re-opened without a corresponding update to this document.

| # | Open Question | Decision | Rationale |
|---|---|---|---|
| 1 | **MongoDB vs PostgreSQL** | **MongoDB** | Module objects contain deeply nested arrays (`conversation_history`, `notes.questions`) that are queried and written as complete documents. Document storage avoids join complexity and schema migrations as conversation arrays grow unboundedly. Structured progress queries (e.g., "how many modules has the student completed?") can be served with MongoDB aggregation pipelines without losing the document-model advantage. |
| 2 | **Notes editability** | **Student-editable after generation** | AI generates the initial notes object on-exit; the student can edit the free-text portions (summary lines, question annotations) afterwards. Rationale: students learning actively benefit from annotating their own notes; however the AI-generated snapshot must be preserved as a separate `ai_generated` sub-field so the L2 forward-memory context always references the canonical AI version, not a student-altered copy. |
| 3 | **Notable question classification rule** | **A question is "notable" if it asks for clarification of a concept, requests an example, expresses explicit confusion, or introduces a topic not yet covered in the current session. A question is "trivial" if it is purely navigational ("what page?", "how long is this section?"), a repeat of the immediately prior question, or a simple acknowledgement ("ok", "got it", "thanks").** | This rule can be evaluated deterministically by the AI during notes generation without requiring a separate classification model. It captures learning-signal questions while discarding conversational noise. |
| 4 | **First-message behaviour (new session)** | **Proactive hybrid framing message** | When a student opens a module for the first time the AI sends a 2–3 line opening message that: (a) names the module topic, (b) states 1–2 specific things the student will be able to explain or do after completing it, and (c) ends with an open invitation ("Where would you like to start?"). The AI then waits. It does not deliver a lecture. |
| 5 | **Returning student recap** | **Yes — brief one-paragraph recap on return** | When a student reopens a module with prior conversation history, the AI opens with a single paragraph recap: what was covered, any concepts the student found difficult (sourced from prior session's conversation), and what remains. This restores working memory without replaying the full chat log. |
| 6 | **Context window budget strategy** | **Sliding window with L3 hard cap of 40 most-recent exchanges** | The current module's `conversation_history` (L3) is always included in full up to 40 exchange pairs (student + AI = 1 pair). Beyond 40 pairs, the oldest exchanges are dropped from the live context — they are still persisted in the database but not sent to the AI. L2 notes from prior modules compensate for the loss of early-session context. This cap is implemented server-side on `POST /modules/{id}/messages` before AI API call assembly. The 40-pair cap can be tuned via a backend environment variable without code changes. |
| 7 | **AI proactive prerequisite reference** | **Yes — conditional on detected confusion signal** | If the AI's response identifies a student is confused about a concept that is covered in a prerequisite module's notes (L2 context), the AI is permitted — and instructed via system prompt — to reference that prior module by name and briefly restate the relevant concept. The AI must not redirect the student away from the current module; the reference must be inline and concise (1–2 sentences). |
| 8 | **Figures, tables, and equations handling** | **Strip silently; flag in module metadata** | In v1, non-text content (figures, tables, equations) is stripped from `source_text` during ingestion. The module object gains a boolean field `has_non_text_content: true/false` so the UI can display a static notice: "This module contains figures or equations not shown in the text view." No OCR or rendering is attempted. |
| 9 | **Notes object schema** | **Structured JSON with two top-level fields** | Notes are stored as a structured object: `{ "ai_generated": { "summary": "<5–8 line string>", "notable_questions": ["<question text>", ...] }, "student_edits": { "summary": "<student-modified string or null>", "annotations": ["<free text>", ...] } }`. The L2 context assembler always reads from `ai_generated` to ensure AI forward memory is never contaminated by student edits. |
| 10 | **Authentication design** | **JWT-based auth; student_id on every database document** | Every book, module, and notes document is tagged with a `student_id` at creation time. All API endpoints verify the JWT and enforce that `student_id` in the token matches `student_id` on the requested resource. No cross-student data leaks are possible at the query layer. |
| 11 | **PDF library choice (capability requirement)** | **Must support structured TOC extraction (bookmark tree) and page-range text extraction** | The Architect chooses the specific library, but the product requirement is: the library must expose the PDF bookmark/outline tree as a structured hierarchy (not just flat headings), and must extract plain text by page range with character-level fidelity. The PM does not mandate PyMuPDF vs pdfplumber. |
| 12 | **AI model choice** | **Claude claude-sonnet-4-6 as primary; model is a backend config value** | Claude claude-sonnet-4-6 has a 200K-token context window (sufficient for L1+L2+L3 assembly) and strong instruction-following for grounded tutoring. The model identifier is stored in a backend environment variable — switching models requires no code changes. |
| 13 | **Exact AI subdivision threshold** | **Sections exceeding 10 pages (approximately 5,000 words at ~500 words/page) trigger AI-assisted subdivision** | The threshold is evaluated after plain-text extraction. Sections between 4–10 pages are kept as single modules. Sections under 4 pages are kept as single modules. Only sections above 10 pages invoke the subdivision prompt. |

---

## 2. User Stories

Stories are grouped by feature area. Each story ID is used to link to Acceptance Criteria.

### US-01: Book Upload

**As a student**, I want to upload a PDF textbook so that the platform structures it into a browsable module tree I can learn from.

### US-02: Upload Progress Visibility

**As a student**, I want to see the status of my PDF being processed (pending, processing, ready, failed) so that I know when I can start learning.

### US-03: Module Tree Browsing

**As a student**, I want to browse the full chapter and module hierarchy of my uploaded book so that I can navigate to any topic directly.

### US-04: First Session Open

**As a student**, I want the AI tutor to greet me with a short framing message when I open a module for the first time so that I understand what I am about to learn and how to engage.

### US-05: Returning to an Existing Session

**As a student**, I want the AI tutor to briefly recap what we covered last time when I reopen a module so that I can pick up without re-reading the entire chat history.

### US-06: Chat Tutoring

**As a student**, I want to send messages to the AI tutor and receive responses that are grounded in the book's text so that I learn the material accurately without being misled by hallucinated content.

### US-07: AI Prerequisite Reference

**As a student**, I want the AI tutor to remind me of relevant concepts from prior modules when I appear confused so that I can resolve foundational gaps without leaving the current module.

### US-08: Exit and Notes Generation

**As a student**, I want the platform to automatically generate structured notes when I exit a module so that I do not have to manually summarise what I learned.

### US-09: Notes Review

**As a student**, I want to view the AI-generated notes for any completed module so that I can use them for exam revision.

### US-10: Notes Editing

**As a student**, I want to annotate or edit the summary section of my notes after they are generated so that I can add my own insights on top of the AI-generated content.

### US-11: Non-Text Content Awareness

**As a student**, I want to see a notice when a module contains figures, tables, or equations that are not shown in text form so that I am not confused by references to visual content in the AI's explanations.

### US-12: Per-Student Data Isolation

**As a student**, I want my books, modules, notes, and conversation history to be completely invisible to other students so that my learning data remains private.

### US-13: System — Ingestion Pipeline

**As the system**, I want to parse an uploaded PDF's table of contents, extract text per section, apply size-normalisation rules, and create a structured module tree so that every module is ready for AI tutoring without manual setup.

### US-14: System — Context Assembly

**As the system**, I want to assemble the correct four-level context (L1 source text, L2 prior module notes, L3 current session history, and never L4 full prior conversations) before every AI call so that the AI tutor has accurate, bounded context.

### US-15: System — Context Window Enforcement

**As the system**, I want to enforce a 40-exchange-pair hard cap on the L3 conversation history sent to the AI so that the context window budget is never exceeded regardless of how long a student's session becomes.

---

## 3. Acceptance Criteria

---

### US-01: Book Upload

- Submitting a valid PDF to `POST /books` returns HTTP 202 with a `book_id` and `status: "pending"` within 3 seconds regardless of file size.
- The endpoint rejects non-PDF files with HTTP 400 and a clear error message before any processing begins.
- The endpoint rejects PDFs with no machine-readable TOC with HTTP 422 and message "No machine-readable table of contents found; scanned PDFs are not supported in v1."
- Each uploaded book is tagged with the authenticated `student_id` at creation time; no other student's `student_id` is attached.
- A duplicate upload of the same PDF by the same student creates a new `book_id` (deduplication is out of scope for v1).

---

### US-02: Upload Progress Visibility

- `GET /books/{id}/modules` returns `status: "processing"` (and an empty `modules` array) until ingestion completes.
- Once ingestion succeeds the response contains `status: "ready"` and the full populated `modules` array.
- If ingestion fails, `status: "failed"` is returned with a human-readable `error_message` field.
- A student requesting status for a `book_id` that belongs to a different student receives HTTP 403 (not 404, to avoid enumeration leaking existence).

---

### US-03: Module Tree Browsing

- `GET /books/{id}/modules` returns a hierarchical structure: chapters as top-level nodes, each containing an ordered array of module objects.
- Each module node in the tree exposes at minimum: `module_id`, `title`, `sequence`, `chapter`, `estimated_read_time`, `has_non_text_content`.
- Modules are ordered by their `sequence` field within each chapter; chapters are ordered by their ordinal position in the original TOC.
- A book with zero successfully ingested modules returns an empty chapter array (not an error).
- The response is scoped to the authenticated student — modules from other students' books are never included.

---

### US-04: First Session Open

- When `GET /modules/{id}` is called and `conversation_history` is empty, the frontend must render the AI's proactive opening message (sourced from a system-initiated first message, not from a prior student turn).
- The opening message names the module topic, states 1–2 learning outcomes, and ends with an open invitation to the student.
- The opening message is delivered as a synthetic AI turn via the module object's `conversation_history`; it is stored so returning to the module does not repeat it.
- The opening message is 2–3 lines maximum; it must not exceed 80 words.
- A module with zero prior sessions shows no L2 context in the AI's assembled prompt (empty prior notes array is valid and expected).

---

### US-05: Returning to an Existing Session

- When `GET /modules/{id}` is called and `conversation_history` is non-empty, the frontend must render the full prior conversation in the chat panel.
- The system generates a one-paragraph recap message as the most-recent AI turn only if the last message in `conversation_history` was sent more than 24 hours ago (to avoid redundant recaps within the same day).
- The recap references specific concepts from the prior session (drawn from L3 history), not a generic "welcome back" message.
- The recap is 3–5 sentences maximum and must not introduce new concepts not already covered in the session.
- Returning to a module mid-ingestion (status not "ready") returns HTTP 409 with an appropriate message.

---

### US-06: Chat Tutoring

- `POST /modules/{id}/messages` accepts `{ "message": "<student text>" }` and returns the AI's response within 30 seconds (streaming optional in v1, polling acceptable).
- Every AI response must be grounded in the module's `source_text`; the system prompt must explicitly instruct the AI to cite or stay within the book's content and flag when it is offering a real-world example as an analogy (not canon).
- The AI response is appended to `conversation_history` as `{ "role": "assistant", "content": "<text>", "timestamp": "<ISO8601>" }` and persisted before the HTTP response is returned.
- Sending a message to a module that belongs to another student returns HTTP 403.
- Sending an empty message string returns HTTP 400 with a validation error before any AI call is made.
- Messages exceeding 2,000 characters are rejected with HTTP 400 ("Message too long; maximum is 2,000 characters").

---

### US-07: AI Prerequisite Reference

- If the AI detects confusion about a concept that appears in a prior module's `ai_generated.summary` (L2 context), the response may include a one-sentence reference to the prior module by title.
- The reference must be inline within the tutoring response; the AI must not instruct the student to leave the current module.
- The reference is triggered at most once per student message — not in every response.
- If no prior module notes are available (L2 is empty), this feature is silently inactive; no placeholder text is shown.

---

### US-08: Exit and Notes Generation

- `POST /modules/{id}/notes/generate` is called by the frontend when the student navigates away from a module view.
- The endpoint returns HTTP 202 immediately and generates notes asynchronously; the student is not blocked on notes generation.
- Notes are generated only if `conversation_history` contains at least 2 student turns; modules exited immediately without interaction produce no notes object (field remains `null`).
- The generated `ai_generated.summary` is 5–8 lines (approximately 100–160 words).
- The generated `ai_generated.notable_questions` list contains only questions that meet the notable classification rule (conceptual clarification, example request, explicit confusion, or off-topic introduction); navigational or acknowledgement messages are excluded.
- A second call to `POST /modules/{id}/notes/generate` on a module that already has notes overwrites the `ai_generated` sub-field but does not overwrite `student_edits`.

---

### US-09: Notes Review

- `GET /modules/{id}/notes` returns the full notes object including both `ai_generated` and `student_edits` fields.
- If notes have not yet been generated (no completed session), the endpoint returns `{ "notes": null }` with HTTP 200 — not a 404.
- Notes for a module belonging to another student return HTTP 403.
- The `ai_generated.summary` field is always present and non-empty if notes exist.
- The `ai_generated.notable_questions` array may be empty (if the session contained no notable questions) but must always be an array, never `null`.

---

### US-10: Notes Editing

- The frontend renders the `student_edits.summary` field in an editable text area; if `null`, it is pre-populated with the `ai_generated.summary` as the starting point.
- Student edits are saved via `PUT /modules/{id}/notes` (a v1 endpoint; see Feature Backlog) which updates only the `student_edits` sub-field.
- Saving student edits does not modify `ai_generated` in any way; the AI's canonical notes are immutable post-generation.
- The L2 context assembler reads exclusively from `ai_generated`, never from `student_edits`.
- Student edit saves return HTTP 200 with the updated notes object.

---

### US-11: Non-Text Content Awareness

- During ingestion, if any page in a module's page range contains a detected image, table, or equation block, `has_non_text_content` is set to `true` on the module object.
- The module tree response and the single-module response both expose `has_non_text_content`.
- The frontend must display a static banner in the module view when `has_non_text_content` is `true`: "This module contains figures, tables, or equations that are not shown in the text view."
- The AI system prompt for modules with `has_non_text_content: true` must include: "This module may reference figures or equations not available in the extracted text. Acknowledge their absence if the student asks about visual content."
- The `has_non_text_content` flag is set at ingestion time and is immutable thereafter.

---

### US-12: Per-Student Data Isolation

- Every document in the database (book, module, notes) carries a `student_id` field set at creation time.
- All read and write API endpoints extract `student_id` from the verified JWT and apply it as a mandatory query filter.
- A valid JWT belonging to student A querying a resource owned by student B returns HTTP 403 — not the resource, not a 404.
- An expired or missing JWT returns HTTP 401 on all protected endpoints.
- There is no admin endpoint in v1 that bypasses `student_id` filtering.

---

### US-13: System — Ingestion Pipeline

- Ingestion is triggered asynchronously after `POST /books` returns 202; the student is not blocked waiting for parsing to complete.
- Step 1 extracts the TOC as a structured hierarchy: each entry has `title`, `page_start`, `page_end`, `level` (chapter vs section vs subsection).
- Step 2 applies size normalisation: sections under 4 pages become single modules as-is; sections 4–10 pages become single modules as-is; sections over 10 pages are passed to the AI subdivision prompt.
- Step 3 creates one module object per extracted section with all 11 fields populated; `conversation_history` initialises as an empty array; `notes` initialises as `null`.
- If AI subdivision fails for an oversized section (AI API error), the section is stored as a single oversized module rather than blocking ingestion; `ingestion_warnings` lists the affected sections.
- Ingestion sets `book.status` to `"ready"` only after all modules are successfully created.

---

### US-14: System — Context Assembly

- Before every `POST /modules/{id}/messages` call to the AI, the system assembles context in this exact order: (1) system prompt with grounding instructions, (2) L1: `source_text` + `key_concepts`, (3) L2: `ai_generated` notes from all prior completed modules ordered by sequence, (4) L3: current session `conversation_history` (capped per US-15).
- L4 (full prior conversation histories) is never included; only the L2 compressed notes are forwarded.
- If L2 is empty (first module in the book or no prior modules have notes), the context is assembled without the L2 block — no placeholder text is injected.
- The total assembled context is logged (token count estimate) server-side for monitoring; if the estimate exceeds 180,000 tokens the system logs a warning but does not block the request in v1.
- The system prompt explicitly instructs the AI: (a) stay grounded in `source_text`, (b) label real-world examples as analogies, (c) reference prior module concepts inline if confusion is detected, (d) never claim information beyond the book content.

---

### US-15: System — Context Window Enforcement

- The L3 conversation history sent to the AI is capped at the 40 most-recent exchange pairs (student message + AI response = 1 pair).
- Exchange pairs beyond the 40-pair cap are excluded from the context assembled for the AI but remain fully persisted in the database.
- The 40-pair cap is configurable via a backend environment variable `MAX_CONVERSATION_PAIRS`; the default is 40.
- The cap is enforced server-side on every `POST /modules/{id}/messages` request, before any AI API call.
- The student-facing chat UI always renders the full conversation history from the database, regardless of the AI context cap — the cap is invisible to the student.

---

## 4. Feature Backlog (v1 only)

Features are prioritised P1 (must ship) through P3 (ship if time permits). All P1 and P2 items are required for the v1 learning loop to function.

| Priority | Feature | Why v1 | API Endpoint(s) |
|---|---|---|---|
| P1 | **PDF Upload and Ingestion Trigger** | Entry point — no learning is possible without it | `POST /books` |
| P1 | **Ingestion Pipeline — TOC Extraction and Module Creation** | Converts raw PDF into structured learning objects | Internal async job; `GET /books/{id}/modules` exposes result |
| P1 | **Module Tree View** | Student must be able to navigate to any module | `GET /books/{id}/modules` |
| P1 | **Single Module Fetch** | Required to open a tutoring session | `GET /modules/{id}` |
| P1 | **Chat Tutoring with Grounded AI** | Core learning interaction | `POST /modules/{id}/messages` |
| P1 | **Four-Level Context Assembly (L1+L2+L3, never L4)** | Quality of AI tutoring depends entirely on correct context; L4 exclusion prevents context overflow | `POST /modules/{id}/messages` |
| P1 | **Notes Generation on Exit** | L2 forward memory depends on notes; without notes the AI loses cross-module continuity | `POST /modules/{id}/notes/generate` |
| P1 | **Notes Fetch** | Student revision material; also validates notes generation worked | `GET /modules/{id}/notes` |
| P1 | **JWT Authentication and Per-Student Data Isolation** | Multi-student platform; privacy is non-negotiable | All endpoints |
| P1 | **First-Message Proactive Opening** | Cold-start UX — a blank chat window with no prompt is a bad first experience | `GET /modules/{id}` (on empty history) |
| P2 | **Returning Student Session Recap** | Reduces cognitive re-entry cost; improves retention across multi-day study sessions | `GET /modules/{id}` (on non-empty history, 24-hour threshold) |
| P2 | **AI Prerequisite Reference (Inline)** | Prevents students from being stuck on foundational gaps without leaving the module | `POST /modules/{id}/messages` (via system prompt + L2 context) |
| P2 | **Context Window Cap Enforcement (40-pair sliding window)** | Without this, long sessions will eventually exceed context limits and produce degraded AI responses | `POST /modules/{id}/messages` |
| P2 | **Non-Text Content Flag and UI Banner** | Prevents student confusion when the AI references visual content that isn't shown | `GET /modules/{id}`, `GET /books/{id}/modules` |
| P2 | **AI-Assisted Module Subdivision (for oversized sections >10 pages)** | Without this, large chapters become unusably long single modules | Async ingestion job |
| P3 | **Student Notes Editing** | Enhances student ownership of notes; not critical to the tutoring loop | `PUT /modules/{id}/notes` (new endpoint) |
| P3 | **Upload Status Polling** | Improves UX for large PDFs with long ingestion times; not blocking | `GET /books/{id}/modules` (via `status` field) |

### Additional v1 Endpoint

The notes editing story (US-10) requires one endpoint not in the original spec:

| Method | Endpoint | Purpose |
|---|---|---|
| `PUT` | `/modules/{id}/notes` | Update `student_edits` sub-field of notes; must not touch `ai_generated` |

---

## 5. Out of Scope (confirmed)

The following items are explicitly excluded from v1. Any implementation work on these items requires a PRD update and architect review.

### Carried Forward from Project.md

| Item | Reason Deferred |
|---|---|
| Scanned PDFs and OCR | Requires a separate OCR processing pipeline; quality is non-trivial; excluded per original spec |
| Audio tutoring | Entirely different delivery modality; deferred to Phase 2 per original spec |
| Regional language support | Localisation and translation infrastructure not in scope; deferred to Phase 2 per original spec |
| Copyright handling | Legal review required; no automated copyright detection or enforcement in v1 |
| Multimodal support (diagrams, equations rendered) | Requires multimodal AI pipeline and equation rendering (e.g., MathJax); deferred to Phase 2 |

### Additional Items Deferred by PM (not in original spec)

| Item | Reason Deferred |
|---|---|
| PDF deduplication (same book uploaded twice) | Adds complexity to ingestion; not essential to learning loop; v2 candidate |
| Flashcard and quiz generation | Mentioned in Future Phases; requires separate generation pipeline; not v1 |
| Collaborative / shared notes | Multi-student data model changes are significant; not v1 |
| Search across modules or books | Full-text search infrastructure (e.g., Elasticsearch) is out of scope for v1 |
| Progress tracking dashboard | Aggregate analytics require additional schema design; not v1 |
| Notification system (ingestion complete email/push) | Infrastructure overhead; polling is sufficient for v1 |
| Mobile-native app | Web-responsive design only in v1; native app is post-v1 |
| Admin panel or instructor view | v1 is student-only; no multi-role access model |
| Rate limiting per endpoint | Security infrastructure; deferred to v1.1 but noted as a pre-production requirement |
| Streaming AI responses (SSE / WebSockets) | Polling-based response is acceptable for v1 MVP; streaming improves UX in v1.1 |

---

## Appendix A: REST Endpoint Coverage Map

This table verifies every REST endpoint in the spec (plus the one added by this PRD) is covered by at least one user story.

| Endpoint | User Story Coverage |
|---|---|
| `POST /books` | US-01, US-02, US-13 |
| `GET /books/{id}/modules` | US-02, US-03, US-11, US-13 |
| `GET /modules/{id}` | US-04, US-05, US-11, US-12 |
| `POST /modules/{id}/messages` | US-06, US-07, US-14, US-15 |
| `GET /modules/{id}/notes` | US-09, US-10 |
| `POST /modules/{id}/notes/generate` | US-08 |
| `PUT /modules/{id}/notes` *(new)* | US-10 |

---

## Appendix B: Four-Level Context Strategy Traceability

| Context Level | Defined In | Covered In Acceptance Criteria |
|---|---|---|
| L1: `source_text` + `key_concepts` | Project.md §Conversation & Context | US-14 AC bullet 1 |
| L2: Prior module `ai_generated` notes | Project.md §Notes System | US-14 AC bullets 1–3; US-07 AC bullet 1; US-04 AC bullet 5 |
| L3: Current session `conversation_history` (capped) | Project.md §Conversation & Context | US-14 AC bullet 1; US-15 all ACs |
| L4: Full prior conversation histories (excluded) | Project.md §Conversation & Context | US-14 AC bullet 2 |

---

## Appendix C: Module Sizing Rules Traceability

| Rule | Threshold | Covered In |
|---|---|---|
| Small section — keep as-is | < 4 pages | US-13 AC bullet 3 |
| Medium section — keep as-is | 4–10 pages | US-13 AC bullet 3 |
| Large section — AI subdivision | > 10 pages (~5,000 words) | US-13 AC bullets 3–5; Design Decision #13 |

---

## Appendix D: Notes Dual-Purpose Traceability

| Notes Purpose | Where Defined | User Story | Acceptance Criteria |
|---|---|---|---|
| Student revision material | Project.md §Notes System | US-09, US-10 | US-09 all ACs; US-10 all ACs |
| AI forward memory (L2 context) | Project.md §Notes System | US-14, US-08 | US-14 AC bullets 1–3; US-08 AC bullet 6 |
| Immutability of `ai_generated` sub-field | PRD Decision #2, #9 | US-10 | US-10 AC bullets 3–4 |
