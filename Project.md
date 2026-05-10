# AI-Powered Book Learning Platform — Project Specification

---

## Overview

A web-based platform that transforms any uploaded textbook PDF into a self-contained, AI-assisted learning environment. Students upload a digital PDF, the platform automatically structures it into chapters and modules, and each module comes with a persistent AI tutoring session. The AI acts as a teacher — grounded in the book's content, able to explain concepts in simple language, and capable of drawing real-world examples to aid understanding.

---

## Core Concepts

- **Module-scoped persistent conversation** — each module retains its full conversation history so students can leave and return exactly where they left off.
- **Notes as dual-purpose objects** — auto-generated after each session, serving as both exam revision material for the student and forward memory for the AI in subsequent modules.
- **TOC-first structuring** — the book's own table of contents defines module boundaries; AI only intervenes when a section is too large for a single focused conversation.

---

## System Architecture

The platform has three major subsystems operating in sequence:

1. **Ingestion Pipeline** — parses the PDF and creates the module tree
2. **Learning Engine** — loads module content and initialises the AI tutoring session
3. **Conversation & Context System** — manages what the AI knows and remembers

### High-Level Flow

1. Student uploads a clean digital PDF with a machine-readable Table of Contents.
2. Ingestion Pipeline parses the PDF, extracts the TOC, and creates a structured hierarchy of chapter and module objects stored in the database.
3. Student browses the module tree and opens a module.
4. Learning Engine loads the module's source text, prior module notes, and current conversation history, then initialises the AI tutoring session.
5. Student chats with the AI tutor. The AI explains content, answers questions, and provides examples grounded in the book.
6. When the student exits, notes are auto-generated from the session and stored for future reference and AI context forwarding.

---

## Ingestion Pipeline

Accepts clean digital PDFs with a machine-readable Table of Contents. Scanned PDFs and OCR are deferred to a future version.

### Step 1 — PDF Parsing
Extract the full Table of Contents (chapter titles, section titles, page numbers) and the raw text content mapped to each section.

### Step 2 — TOC-First Module Extraction
Each numbered sub-section in the TOC (e.g., "3.2 Displacement and Distance") becomes a candidate module. Size-normalisation is then applied:

- Sections **under ~4 pages** → kept as a single module as-is
- Sections **over ~10 pages** → passed to the AI for semantic sub-division into concept chunks
- The TOC is the skeleton; AI intervention only occurs for oversized sections

### Step 3 — Module Object Creation
Each extracted section is stored as a structured module object in the database (see Module Structure below).

---

## Module Structure

A module is the fundamental learning unit of the platform — not merely a text chunk, but a complete learning object.

| Field | Description |
|---|---|
| `module_id` | Unique identifier (e.g., `book_xyz_ch3_m2`) |
| `title` | Section title from the TOC |
| `sequence` | Ordinal position within the chapter |
| `chapter` | Parent chapter name |
| `source_text` | Raw extracted text from the PDF — the AI's ground truth for this module |
| `summary` | AI-generated 3–5 line overview of the module concept |
| `prerequisites` | List of `module_id`s recommended to complete before this one |
| `key_concepts` | Core concepts covered (e.g., 'average velocity', 'scalar vs vector') |
| `estimated_read_time` | Estimated reading time in minutes |
| `conversation_history` | Array of all messages in this module's tutoring session |
| `notes` | Auto-generated compressed notes — module summary + notable student questions |

---

## Conversation & Context Architecture

The AI's quality depends entirely on what's in its context window when a student opens a module. The goal is enough continuity to be a coherent tutor, without exceeding context limits by replaying every prior conversation in full.

### Four-Level Layered Context Strategy

| Level | Content | Included? | Reason |
|---|---|---|---|
| L1 | Module `source_text` + `key_concepts` | Always | The AI must know the book content deeply |
| L2 | Notes from all prior completed modules | Always | Compressed forward memory; no full replay needed |
| L3 | Full conversation of the current module session | Always | Maintains within-session continuity |
| L4 | Full conversation history of all prior modules | Never | Too large; replaced entirely by L2 notes |

---

## Notes System

Notes are a core architectural component, not a standalone UI feature.

**For the student** — compact revision material; review all module notes instead of re-reading full conversation histories during exam prep.

**For the AI** — compressed forward memory (L2). When a student enters Module 4, the AI knows from Module 3's notes what the student struggled with — without being given the entire prior conversation.

### Generation
- Triggered **on-exit** — automatically when the student leaves a module.
- The AI reviews the full session conversation and the module source text, then produces a structured notes object.

### Notes Object Contents
- A **5–8 line summary** of the module's core concepts
- A **curated list of notable questions** the student asked during the session

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React — book browser, module viewer, chat interface |
| Backend | FastAPI (Python) — REST API for ingestion, module management, conversation routing |
| Database | MongoDB or PostgreSQL — books, module objects, conversations, notes |
| AI / Conversation | Claude Sonnet, GPT-4, or Gemini 1.5 Pro — to be finalised based on cost and context window requirements |
| PDF Processing | PyMuPDF or pdfplumber — TOC extraction and text chunking |
| Async | Python `async/await` — non-blocking AI API calls |

---

## REST API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/books` | Upload a new book (PDF ingestion trigger) |
| `GET` | `/books/{id}/modules` | Fetch the full module tree for a book |
| `GET` | `/modules/{id}` | Fetch a single module object |
| `POST` | `/modules/{id}/messages` | Send a chat message in a module's tutoring session |
| `GET` | `/modules/{id}/notes` | Fetch the generated notes for a module |

---

## UI Flow

```
Login → Book Library → Book Detail (Chapter + Module Tree) → Module View
```

**Module View layout** — split panel:
- Left/main panel: AI explanation and source content
- Right panel: Conversation interface (chat window)

---

## Confirmed Design Decisions

| Question | Decision |
|---|---|
| Supported formats in v1 | Clean digital PDFs with a machine-readable TOC only |
| Module boundary logic | TOC-first; AI subdivides sections longer than ~10 pages |
| Module object schema | 11-field structured object (defined above) |
| Cross-module context management | 4-level layered strategy — notes replace full prior conversations |
| Notes generation trigger | On-exit — automatically when the student leaves a module |
| Notes contents | Module concept summary + curated notable student questions |
| AI knowledge scope | Book-grounded; real-world examples permitted to aid understanding |
| Audio support in v1 | No — deferred to Phase 2 |
| Book ownership | Per-student — each student's books, modules, and notes are fully isolated |

---

## Open Questions (To Resolve During Implementation)

### Ingestion Pipeline
- PyMuPDF vs pdfplumber — which provides better TOC extraction accuracy across different PDF structures?
- What is the exact token/page threshold that triggers AI-assisted sub-division of an oversized section?
- How should figures, tables, and equations be handled — stripped entirely, described in text, or flagged for future multimodal support?

### Conversation Architecture
- What is the exact system prompt structure for a module tutoring session? Must keep the AI grounded in source text while permitting real-world examples.
- How is the context window budget managed as a module conversation grows across many return visits?
- Should the AI proactively reference a prerequisite module if a student appears confused about prior concepts?

### Notes System
- What is the exact rule for classifying a student question as 'notable' (store in notes) vs 'trivial' (discard)?
- Should notes be editable by the student, or AI-generated and read-only?
- What is the notes object schema — structured JSON fields or free-text markdown?

### First Message Behaviour
- When a student opens a module for the first time, should the AI proactively introduce the topic or wait? Current leaning: a 2–3 line hybrid framing message, then wait.
- For a returning student, should the AI open with a brief recap of the prior session?

### Data Model
- Final choice between MongoDB (document store, natural fit for conversation arrays) and PostgreSQL (relational, better for structured progress queries).
- Authentication design: ensuring complete isolation of each student's books, modules, and notes.

---

## Out of Scope for v1

- Scanned PDFs / OCR-based extraction
- Audio tutoring
- Regional language support
- Copyright handling
- Multimodal support (diagrams, equations)

---

## Future Phases (Post v1)

- Scanned PDF support via OCR
- Multimodal support for books with diagrams and equations
- Audio tutoring with regional language translation
- Flashcard and quiz generation from notes
- Collaborative features — multiple students working through the same book with shared notes