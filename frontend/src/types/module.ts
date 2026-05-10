// Module types mirroring ARCHITECTURE.md §4.3 — all 11 spec fields plus additional fields

import type { Notes } from './notes';

export type ConversationRole = 'user' | 'assistant' | 'system';

export type NotesGenerationStatus = 'idle' | 'in_progress' | 'completed' | 'failed';

export interface ConversationTurn {
  role: ConversationRole;
  content: string;
  timestamp: string;
  is_synthetic_opening: boolean;
  is_recap: boolean;
}

export interface Module {
  // Core 11 spec fields
  module_id: string;
  title: string;
  sequence: number;
  chapter: string;
  source_text: string;
  summary: string;
  prerequisites: string[];
  key_concepts: string[];
  estimated_read_time: number;
  conversation_history: ConversationTurn[];
  notes: Notes | null;

  // Additional fields from PRD decisions
  book_id: string;
  student_id: string;
  chapter_index: number;
  page_start: number;
  page_end: number;
  current_page: number | null;  // page the tutor is currently teaching; null = not started
  has_non_text_content: boolean;
  ingestion_warnings: string[];
  notes_generation_status: NotesGenerationStatus;
  notes_generation_started_at: string | null;
  last_message_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AssistantResponse {
  role: 'assistant';
  content: string;
  timestamp: string;
  module_id: string;
  context_token_estimate: number;
}

export interface PostMessagePayload {
  message: string;
}
