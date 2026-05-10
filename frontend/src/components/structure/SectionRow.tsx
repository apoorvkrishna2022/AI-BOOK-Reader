// Single section editor row: editable title, page_start, page_end, delete button.
// Uses local state for inputs — parent is notified only on blur to avoid
// re-rendering every row on every keystroke.
import { memo, useState, useEffect } from 'react';
import type { StructureSection } from '../../types/book';

interface Props {
  section: StructureSection;
  chapterIdx: number;
  sectionIdx: number;
  totalPages: number;
  error: string | null;
  onUpdate: (chapterIdx: number, sectionIdx: number, patch: Partial<StructureSection>) => void;
  onRemove: (chapterIdx: number, sectionIdx: number) => void;
}

function TrashIcon() {
  return (
    <svg className="h-3.5 w-3.5" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M2 4h12M5 4V2h6v2M6 7v5M10 7v5M3 4l1 9h8l1-9" />
    </svg>
  );
}

export const SectionRow = memo(function SectionRow({
  section,
  chapterIdx,
  sectionIdx,
  totalPages,
  error,
  onUpdate,
  onRemove,
}: Props) {
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [localTitle, setLocalTitle] = useState(section.title);
  const [localStart, setLocalStart] = useState(section.page_start);
  const [localEnd, setLocalEnd] = useState(section.page_end);

  // Sync local state when parent resets (Discard changes)
  useEffect(() => { setLocalTitle(section.title); }, [section.title]);
  useEffect(() => { setLocalStart(section.page_start); }, [section.page_start]);
  useEffect(() => { setLocalEnd(section.page_end); }, [section.page_end]);

  const hasError = error !== null;
  const pageOrderError = localStart > localEnd;

  const baseInputClass = [
    'rounded-md border px-2 py-1 text-sm outline-none focus:ring-1',
    hasError
      ? 'border-red-300 bg-red-50 focus:ring-red-400'
      : 'border-gray-200 bg-white focus:ring-blue-400',
  ].join(' ');

  if (confirmDelete) {
    return (
      <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2">
        <span className="flex-1 text-xs text-red-700">Delete this section?</span>
        <button
          onClick={() => onRemove(chapterIdx, sectionIdx)}
          className="rounded px-2 py-0.5 text-xs font-medium text-white bg-red-600 hover:bg-red-700"
        >
          Yes
        </button>
        <button
          onClick={() => setConfirmDelete(false)}
          className="rounded px-2 py-0.5 text-xs font-medium text-gray-700 border border-gray-300 hover:bg-gray-100"
        >
          No
        </button>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-1">
      <div
        className={[
          'flex items-center gap-2 rounded-lg border px-3 py-2',
          hasError ? 'border-red-300 bg-red-50' : 'border-gray-100 bg-white',
        ].join(' ')}
      >
        {/* Title — local state, commits on blur */}
        <input
          type="text"
          value={localTitle}
          onChange={(e) => setLocalTitle(e.target.value)}
          onBlur={() => {
            if (localTitle !== section.title) {
              onUpdate(chapterIdx, sectionIdx, { title: localTitle });
            }
          }}
          placeholder="Section title"
          aria-label="Section title"
          className={`${baseInputClass} flex-1 min-w-0`}
        />

        {/* Page range — local state, commits on blur */}
        <div className="flex items-center gap-1 shrink-0">
          <span className="text-xs text-gray-400 whitespace-nowrap">Pages:</span>
          <input
            type="number"
            value={localStart}
            min={1}
            max={totalPages}
            onChange={(e) => setLocalStart(Number(e.target.value) || 1)}
            onBlur={() => {
              if (localStart !== section.page_start) {
                onUpdate(chapterIdx, sectionIdx, { page_start: localStart });
              }
            }}
            aria-label="Page start"
            className={`${baseInputClass} w-20 text-center`}
          />
          <span className="text-xs text-gray-400">–</span>
          <input
            type="number"
            value={localEnd}
            min={1}
            max={totalPages}
            onChange={(e) => setLocalEnd(Number(e.target.value) || 1)}
            onBlur={() => {
              if (localEnd !== section.page_end) {
                onUpdate(chapterIdx, sectionIdx, { page_end: localEnd });
              }
            }}
            aria-label="Page end"
            className={`${baseInputClass} w-20 text-center`}
          />
          <span className="text-xs text-gray-400 whitespace-nowrap">(of {totalPages})</span>
        </div>

        {/* Delete button */}
        <button
          onClick={() => setConfirmDelete(true)}
          aria-label="Delete section"
          className="shrink-0 rounded p-1 text-gray-400 hover:bg-red-50 hover:text-red-600"
        >
          <TrashIcon />
        </button>
      </div>

      {pageOrderError && (
        <p className="text-xs text-red-600 pl-3">
          Start page must be &le; end page
        </p>
      )}
    </div>
  );
});
