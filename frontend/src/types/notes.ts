// Notes types mirroring ARCHITECTURE.md §4.3 and PRD Decision #9

export interface AiGeneratedNotes {
  summary: string;
  notable_questions: string[];
  generated_at: string;
  model: string;
}

export interface StudentEdits {
  summary: string | null;
  annotations: string[];
  updated_at: string | null;
}

export interface Notes {
  ai_generated: AiGeneratedNotes | null;
  student_edits: StudentEdits;
}

export interface NotesUpdatePayload {
  summary: string | null;
  annotations: string[];
}
