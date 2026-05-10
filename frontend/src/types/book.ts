// Book types mirroring ARCHITECTURE.md §4.2 and §5.4

export interface BookListItem {
  book_id: string;
  title: string;
  status: BookStatus;
  module_count: number;
  error_message: string | null;
  upload_timestamp: string | null;
  modules_started: number;
  modules_completed: number;
  thumbnail_b64: string | null;
}

export interface ModuleSummary {
  module_id: string;
  title: string;
  sequence: number;
  chapter: string;
  estimated_read_time: number;
  has_non_text_content: boolean;
  page_start: number;
  page_end: number;
  current_page: number | null;
  last_message_at: string | null;  // ISO string or null = never touched
}

export interface Chapter {
  chapter_index: number;
  name: string;
  modules: ModuleSummary[];
}

export type BookStatus = 'pending' | 'processing' | 'ready' | 'failed' | 'extracted';

// ── TOC structure types (used by StructureReviewPage / TOC editor) ──────────

export interface StructureSection {
  title: string;
  page_start: number;
  page_end: number;
  start_heading: string | null;
}

export interface StructureChapter {
  name: string;
  sections: StructureSection[];
}

export interface BookStructure {
  title: string;
  author: string | null;
  total_pages: number;
  extraction_method: string;
  confidence: number;
  chapters: StructureChapter[];
}

export interface Book {
  book_id: string;
  title: string;
  status: BookStatus;
  error_message: string | null;
  ingestion_warnings: string[];
  chapters: Chapter[];
}

export interface UploadBookResponse {
  book_id: string;
  status: string;
  module_count: number;
  title: string;
}
