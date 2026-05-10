// Full-panel notes editor — shown on the right when Notes tab is active.
// Pre-populated with student_edits.summary, falling back to ai_generated.summary.

import { useState, useCallback } from 'react';
import type { ChangeEvent } from 'react';
import type { Notes } from '../../types/notes';
import { formatTimestamp } from '../../lib/time';

interface NotesEditorProps {
  notes: Notes | null;
  onSave: (summary: string | null, annotations: string[]) => Promise<void>;
  isSaving: boolean;
}

export function NotesEditor({ notes, onSave, isSaving }: NotesEditorProps) {
  const initialSummary =
    notes?.student_edits?.summary ?? notes?.ai_generated?.summary ?? '';

  const [summary, setSummary] = useState(initialSummary);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveSuccess, setSaveSuccess] = useState(false);

  const isDirty = summary !== initialSummary;

  const handleChange = useCallback((e: ChangeEvent<HTMLTextAreaElement>) => {
    setSummary(e.target.value);
    setSaveSuccess(false);
  }, []);

  const handleSave = useCallback(async () => {
    setSaveError(null);
    setSaveSuccess(false);
    try {
      const existingAnnotations = notes?.student_edits?.annotations ?? [];
      await onSave(summary || null, existingAnnotations);
      setSaveSuccess(true);
    } catch {
      setSaveError('Failed to save. Please try again.');
    }
  }, [summary, notes, onSave]);

  return (
    <div className="flex h-full flex-col bg-white">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-gray-100 px-5 py-3">
        <div>
          <h2 className="text-sm font-semibold text-gray-800">Your Notes</h2>
          {notes?.student_edits?.updated_at ? (
            <p className="text-xs text-gray-400">
              Last saved {formatTimestamp(notes.student_edits.updated_at)}
            </p>
          ) : (
            <p className="text-xs text-gray-400">
              {notes?.ai_generated
                ? 'Pre-filled from AI summary — edit freely'
                : 'Generate notes first to get a starting draft'}
            </p>
          )}
        </div>
        <button
          onClick={handleSave}
          disabled={isSaving || !summary.trim()}
          className={[
            'rounded-lg px-4 py-1.5 text-sm font-medium transition-colors',
            isSaving || !summary.trim()
              ? 'cursor-not-allowed bg-gray-100 text-gray-400'
              : isDirty
              ? 'bg-blue-600 text-white hover:bg-blue-700 shadow-sm'
              : 'bg-gray-100 text-gray-600 hover:bg-gray-200',
          ].join(' ')}
        >
          {isSaving ? 'Saving…' : isDirty ? 'Save' : 'Saved'}
        </button>
      </div>

      {/* Editor area */}
      <div className="relative flex-1 overflow-hidden">
        {!notes?.ai_generated && !summary && (
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center gap-3 p-8 text-center">
            <svg className="h-10 w-10 text-gray-200" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M16.862 4.487a2.25 2.25 0 113.182 3.182L8.432 19.282a4.5 4.5 0 01-1.897 1.13l-3.073.91.91-3.073a4.5 4.5 0 011.13-1.897L16.862 4.487z" />
            </svg>
            <p className="text-sm text-gray-300">
              Click <strong className="font-medium">Generate Notes</strong> on the left to get an AI-drafted summary, then edit it here.
            </p>
          </div>
        )}
        <textarea
          value={summary}
          onChange={handleChange}
          placeholder="Write your notes here…"
          maxLength={2000}
          className="h-full w-full resize-none bg-transparent p-5 text-sm leading-relaxed text-gray-800 placeholder-gray-300 focus:outline-none"
        />
      </div>

      {/* Footer: char count + status */}
      <div className="flex items-center justify-between border-t border-gray-100 px-5 py-2">
        <div className="flex items-center gap-3">
          {saveError && (
            <p className="text-xs text-red-500">{saveError}</p>
          )}
          {saveSuccess && (
            <p className="text-xs text-green-600">Saved successfully</p>
          )}
        </div>
        <p className="text-xs text-gray-300">{summary.length} / 2000</p>
      </div>
    </div>
  );
}
