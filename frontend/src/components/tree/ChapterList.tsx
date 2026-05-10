// Renders the full chapter → module tree for a book.
// Chapters are collapsible accordions; the first chapter with an in-progress
// module starts expanded. If no in-progress modules exist the first chapter
// starts expanded instead.

import { useState } from 'react';
import { Link } from 'react-router-dom';
import type { Chapter, ModuleSummary } from '../../types/book';
import { ModuleListItem } from './ModuleListItem';

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function isInProgress(mod: ModuleSummary): boolean {
  return (
    mod.last_message_at !== null &&
    (mod.current_page === null || mod.current_page < mod.page_end)
  );
}

/** Index of the first chapter that has at least one in-progress module,
 *  or 0 if none. */
function defaultOpenChapterIndex(chapters: Chapter[]): number {
  const idx = chapters.findIndex((ch) =>
    ch.modules.some(isInProgress),
  );
  return idx === -1 ? 0 : idx;
}

// ---------------------------------------------------------------------------
// ChapterProgress (unchanged from original, kept internal)
// ---------------------------------------------------------------------------

function ChapterProgress({ started, total }: { started: number; total: number }) {
  const pct = total === 0 ? 0 : Math.round((started / total) * 100);
  return (
    <div className="mt-1">
      <div className="mb-1 flex items-center justify-between text-xs text-gray-400">
        <span>
          {started}&nbsp;/&nbsp;{total}&nbsp;module{total !== 1 ? 's' : ''}&nbsp;started
        </span>
        <span>{pct}%</span>
      </div>
      <div className="h-1 w-full overflow-hidden rounded-full bg-gray-100">
        <div
          className="h-1 rounded-full bg-green-400 transition-all"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// ContinueLearning strip (exported so BookPage can place it above the list)
// ---------------------------------------------------------------------------

interface ContinueLearningProps {
  chapters: Chapter[];
}

export function ContinueLearning({ chapters }: ContinueLearningProps) {
  const inProgressModules: Array<{ mod: ModuleSummary; chapterName: string }> =
    [];

  for (const chapter of chapters) {
    for (const mod of chapter.modules) {
      if (isInProgress(mod)) {
        inProgressModules.push({ mod, chapterName: chapter.name });
      }
    }
  }

  // Render nothing if there are no in-progress modules
  if (inProgressModules.length === 0) return null;

  return (
    <section aria-label="Continue Learning">
      <h3 className="mb-3 text-sm font-bold uppercase tracking-widest text-gray-500">
        Continue Learning
      </h3>

      {/* Horizontal scrolling row — hide scrollbar cross-browser */}
      <div
        className="flex gap-3 overflow-x-auto pb-2"
        style={{ scrollbarWidth: 'none', msOverflowStyle: 'none' }}
      >
        {inProgressModules.map(({ mod, chapterName }) => (
          <Link
            key={mod.module_id}
            to={`/modules/${mod.module_id}`}
            className="group flex w-48 flex-shrink-0 flex-col gap-2 rounded-xl border border-gray-100 bg-white p-4 shadow-sm transition-colors hover:border-orange-300 hover:bg-orange-50 hover:shadow-md"
          >
            {/* Module title */}
            <p className="line-clamp-2 text-sm font-semibold leading-tight text-gray-800 group-hover:text-orange-700">
              {mod.title}
            </p>

            {/* Chapter name */}
            <p className="truncate text-xs text-gray-400">{chapterName}</p>

            {/* Status badge */}
            <div className="flex items-center gap-1.5">
              <span className="h-2 w-2 flex-shrink-0 rounded-full bg-orange-400" />
              <span className="text-xs font-medium text-orange-500">
                In progress
              </span>
            </div>

            {/* Page range */}
            <p className="text-xs text-gray-400">
              Pages&nbsp;{mod.page_start}–{mod.page_end}
            </p>
          </Link>
        ))}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// Accordion chapter item
// ---------------------------------------------------------------------------

interface ChapterAccordionProps {
  chapter: Chapter;
  isOpen: boolean;
  onToggle: () => void;
}

function ChapterAccordion({ chapter, isOpen, onToggle }: ChapterAccordionProps) {
  const startedCount = chapter.modules.filter(
    (m) => m.last_message_at !== null,
  ).length;

  return (
    <section>
      {/* Clickable header */}
      <button
        type="button"
        onClick={onToggle}
        className="flex w-full items-start justify-between gap-3 rounded-lg px-1 py-2 text-left transition-colors hover:bg-gray-50"
        aria-expanded={isOpen}
      >
        <div className="flex-1 min-w-0">
          <h3 className="text-xs font-bold uppercase tracking-widest text-gray-400">
            {chapter.name}
          </h3>
          <ChapterProgress
            started={startedCount}
            total={chapter.modules.length}
          />
        </div>

        {/* Chevron */}
        <svg
          className={`mt-0.5 h-4 w-4 flex-shrink-0 text-gray-400 transition-transform duration-200 ${
            isOpen ? 'rotate-90' : 'rotate-0'
          }`}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={2}
          aria-hidden="true"
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="M9 5l7 7-7 7" />
        </svg>
      </button>

      {/* Collapsible module list */}
      {isOpen && (
        <div className="mt-2 mb-4 flex flex-col pl-1">
          {chapter.modules.map((mod, idx) => (
            <ModuleListItem
              key={mod.module_id}
              module={mod}
              isLast={idx === chapter.modules.length - 1}
            />
          ))}
        </div>
      )}
    </section>
  );
}

// ---------------------------------------------------------------------------
// ChapterList (main export)
// ---------------------------------------------------------------------------

interface ChapterListProps {
  chapters: Chapter[];
}

export function ChapterList({ chapters }: ChapterListProps) {
  const initialOpen = defaultOpenChapterIndex(chapters);

  // openState maps chapter_index → boolean. Only chapters explicitly toggled
  // deviate from the default; everything else defaults to closed except the
  // one determined above. We use a Set for O(1) lookups.
  const [openSet, setOpenSet] = useState<Set<number>>(
    () => new Set([chapters[initialOpen]?.chapter_index ?? 0]),
  );

  if (chapters.length === 0) {
    return (
      <p className="text-sm italic text-gray-400">
        No modules found in this book.
      </p>
    );
  }

  function toggleChapter(chapterIndex: number) {
    setOpenSet((prev) => {
      const next = new Set(prev);
      if (next.has(chapterIndex)) {
        next.delete(chapterIndex);
      } else {
        next.add(chapterIndex);
      }
      return next;
    });
  }

  return (
    <div className="flex flex-col gap-2">
      {chapters.map((chapter) => (
        <ChapterAccordion
          key={chapter.chapter_index}
          chapter={chapter}
          isOpen={openSet.has(chapter.chapter_index)}
          onToggle={() => toggleChapter(chapter.chapter_index)}
        />
      ))}
    </div>
  );
}
