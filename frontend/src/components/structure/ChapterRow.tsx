// Chapter accordion: editable name, list of SectionRows, add/delete controls.
// Delete confirmation is controlled by the parent (StructureEditor) to prevent
// stale local state from persisting when chapter indices shift after deletions.
// Local state is used for the name input to avoid re-rendering siblings on every keystroke.
import { memo, useState, useEffect } from 'react';
import { SectionRow } from './SectionRow';
import type { StructureChapter, StructureSection } from '../../types/book';

interface Props {
  chapter: StructureChapter;
  chapterIdx: number;
  totalPages: number;
  errors: Record<string, string>;
  isConfirmingDelete: boolean;
  onRequestDelete: () => void;
  onCancelDelete: () => void;
  onConfirmDelete: () => void;
  onRenameChapter: (chapterIdx: number, name: string) => void;
  onAddSection: (chapterIdx: number) => void;
  onRemoveSection: (chapterIdx: number, sectionIdx: number) => void;
  onUpdateSection: (chapterIdx: number, sectionIdx: number, patch: Partial<StructureSection>) => void;
}

function ChevronIcon({ open }: { open: boolean }) {
  return (
    <svg
      className={`h-4 w-4 shrink-0 transition-transform ${open ? 'rotate-180' : ''}`}
      viewBox="0 0 16 16"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
    >
      <path d="M3 6l5 5 5-5" />
    </svg>
  );
}

export const ChapterRow = memo(function ChapterRow({
  chapter,
  chapterIdx,
  totalPages,
  errors,
  isConfirmingDelete,
  onRequestDelete,
  onCancelDelete,
  onConfirmDelete,
  onRenameChapter,
  onAddSection,
  onRemoveSection,
  onUpdateSection,
}: Props) {
  const [open, setOpen] = useState(true);
  const [localName, setLocalName] = useState(chapter.name);

  // Sync local name when parent resets (Discard changes)
  useEffect(() => { setLocalName(chapter.name); }, [chapter.name]);

  const chapterError = errors['chapter'] ?? null;
  const hasAnyError = Object.keys(errors).length > 0;

  if (isConfirmingDelete) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-4">
        <p className="mb-3 text-sm font-medium text-red-700">
          Delete chapter &ldquo;{chapter.name}&rdquo; and all its sections?
        </p>
        <div className="flex gap-2">
          <button
            onClick={onConfirmDelete}
            className="rounded-lg bg-red-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-red-700"
          >
            Yes, delete
          </button>
          <button
            onClick={onCancelDelete}
            className="rounded-lg border border-gray-200 px-4 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            Cancel
          </button>
        </div>
      </div>
    );
  }

  return (
    <div
      className={[
        'rounded-xl border bg-white shadow-sm',
        hasAnyError ? 'border-red-200' : 'border-gray-200',
      ].join(' ')}
    >
      {/* Chapter header */}
      <div className="flex items-center gap-2 px-4 py-3">
        <button
          onClick={() => setOpen((p) => !p)}
          aria-label={open ? 'Collapse chapter' : 'Expand chapter'}
          className="shrink-0 text-gray-400 hover:text-gray-700"
        >
          <ChevronIcon open={open} />
        </button>

        {open ? (
          <input
            type="text"
            value={localName}
            onChange={(e) => setLocalName(e.target.value)}
            onBlur={() => {
              if (localName !== chapter.name) {
                onRenameChapter(chapterIdx, localName);
              }
            }}
            aria-label="Chapter name"
            placeholder="Chapter name"
            className={[
              'flex-1 rounded-md border px-2 py-1 text-sm font-semibold outline-none focus:ring-1',
              chapterError
                ? 'border-red-300 bg-red-50 focus:ring-red-400'
                : 'border-gray-200 bg-gray-50 focus:ring-blue-400',
            ].join(' ')}
          />
        ) : (
          <button
            onClick={() => setOpen(true)}
            className="flex-1 text-left min-w-0"
          >
            <span className="text-sm font-semibold text-gray-900 truncate block">
              {chapter.name || 'Untitled chapter'}
            </span>
            <span className="text-xs text-gray-400">
              {chapter.sections.length} section{chapter.sections.length !== 1 ? 's' : ''}
              {chapter.sections.length > 0 && (() => {
                const pageStart = Math.min(...chapter.sections.map((s) => s.page_start));
                const pageEnd = Math.max(...chapter.sections.map((s) => s.page_end));
                return ` · pp. ${pageStart}–${pageEnd}`;
              })()}
            </span>
          </button>
        )}

        <button
          onClick={onRequestDelete}
          aria-label="Delete chapter"
          className="shrink-0 rounded p-1 text-gray-400 hover:bg-red-50 hover:text-red-600"
        >
          <svg className="h-4 w-4" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M2 4h12M5 4V2h6v2M6 7v5M10 7v5M3 4l1 9h8l1-9" />
          </svg>
        </button>
      </div>

      {/* Section list */}
      {open && (
        <div className="flex flex-col gap-2 px-4 pb-4">
          {chapter.sections.map((section, si) => (
            <SectionRow
              key={si}
              section={section}
              chapterIdx={chapterIdx}
              sectionIdx={si}
              totalPages={totalPages}
              error={errors[String(si)] ?? null}
              onUpdate={onUpdateSection}
              onRemove={onRemoveSection}
            />
          ))}

          <button
            onClick={() => onAddSection(chapterIdx)}
            className="mt-1 self-start rounded-lg border border-dashed border-blue-300 px-3 py-1.5 text-xs font-medium text-blue-600 hover:border-blue-400 hover:bg-blue-50"
          >
            + Add section
          </button>
        </div>
      )}
    </div>
  );
});
