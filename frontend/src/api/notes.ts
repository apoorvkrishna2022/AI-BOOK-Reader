// Notes API — GET/PUT/POST /modules/{id}/notes(/generate)
import apiClient from './client';
import type { Notes, NotesUpdatePayload } from '../types/notes';

interface NotesContainer {
  notes: Notes | null;
}

interface GenerateNotesResponse {
  module_id?: string;
  status?: string;
  skipped?: boolean;
  reason?: string;
}

export async function getNotes(moduleId: string): Promise<Notes | null> {
  const response = await apiClient.get<NotesContainer>(`/modules/${moduleId}/notes`);
  const data = response.data as NotesContainer;
  return data.notes;
}

export async function generateNotes(moduleId: string): Promise<GenerateNotesResponse> {
  const response = await apiClient.post<GenerateNotesResponse>(
    `/modules/${moduleId}/notes/generate`,
  );
  return response.data as GenerateNotesResponse;
}

export async function putNotes(moduleId: string, edits: NotesUpdatePayload): Promise<Notes> {
  const response = await apiClient.put<Notes>(`/modules/${moduleId}/notes`, edits);
  return response.data as Notes;
}
