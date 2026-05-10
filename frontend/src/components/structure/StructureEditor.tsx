// Top-level TOC editor: renders validation panel + list of ChapterRow + "Add chapter".
// Accepts the return value of useBookStructure as props for testability.
import { useState } from 'react';
import { ChapterRow } from './ChapterRow';
import { StructureValidationPanel } from './StructureValidationPanel';
import type { UseBookStructureReturn } from '../../hooks/useBookStructure';

interface Props extends UseBookStructureReturn {
  totalPages: number;
}

/**
 * Build per-chapter error maps from the flat validation error strings.
 * Errors containing "Chapter N" are associated with chapter index N-1.
 * Errors containing "section" with a quoted title are associated by matching
 * section title or falling back to section index.
 */
function buildChapterErrorMaps(
  errors: string[],
): Record<number, Record<string, string>> {
  const map: Record<number, Record<string, string>> = {};

  for (const err of errors) {
    // Match "Chapter N" pattern
    const chapterMatch = err.match(/Chapter (\d+)/);
    if (!chapterMatch) continue;

    const chapterIdx = parseInt(chapterMatch[1], 10) - 1;
    if (!map[chapterIdx]) map[chapterIdx] = {};

    // If it's a chapter-level error (name cannot be empty)
    if (err.includes('name cannot be empty')) {
      map[chapterIdx]['chapter'] = err;
      continue;
    }

    // Try to find a section index from "section N"
    const sectionIdxMatch = err.match(/section "?(\d+)"?/);
    if (sectionIdxMatch) {
      const si = parseInt(sectionIdxMatch[1], 10) - 1;
      map[chapterIdx][String(si)] = err;
    } else {
      // Associate with the chapter level if we can't pin to a section
      map[chapterIdx]['chapter'] = (map[chapterIdx]['chapter'] ?? '') + ' ' + err;
    }
  }

  return map;
}

export function StructureEditor({
  structure,
  validationErrors,
  isDirty,
  isSaving,
  totalPages,
  addChapter,
  removeChapter,
  renameChapter,
  addSection,
  removeSection,
  updateSection,
}: Props) {
  const chapters = structure?.chapters ?? [];
  const errorMaps = buildChapterErrorMaps(validationErrors);

  // Lifted delete-confirm state — only ONE chapter can be pending delete at a time.
  // Prevents stale local state from leaking across re-renders when chapters shift indices.
  const [chapterToDelete, setChapterToDelete] = useState<number | null>(null);

  const handleConfirmDelete = (ci: number) => {
    removeChapter(ci);
    setChapterToDelete(null);
  };

  return (
    <div className="flex flex-col gap-4">
      <StructureValidationPanel errors={validationErrors} />

      {isDirty && !isSaving && (
        <p className="text-xs text-amber-600 font-medium">You have unsaved changes.</p>
      )}
      {isSaving && (
        <p className="text-xs text-blue-600 font-medium">Saving…</p>
      )}

      <div className="flex flex-col gap-3">
        {chapters.map((chapter, ci) => (
          <ChapterRow
            key={`${chapter.name}-${ci}`}
            chapter={chapter}
            chapterIdx={ci}
            totalPages={totalPages}
            errors={errorMaps[ci] ?? {}}
            isConfirmingDelete={chapterToDelete === ci}
            onRequestDelete={() => setChapterToDelete(ci)}
            onCancelDelete={() => setChapterToDelete(null)}
            onConfirmDelete={() => handleConfirmDelete(ci)}
            onRenameChapter={renameChapter}
            onAddSection={addSection}
            onRemoveSection={removeSection}
            onUpdateSection={updateSection}
          />
        ))}
      </div>

      <button
        onClick={addChapter}
        className="self-start rounded-lg border border-dashed border-blue-400 px-4 py-2 text-sm font-medium text-blue-600 hover:border-blue-500 hover:bg-blue-50"
      >
        + Add chapter
      </button>
    </div>
  );
}
