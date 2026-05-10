// Book detail page: chapter + module tree.
// Polls until status === 'ready'. Shows IngestionStatusBadge while processing.
// Displays overall book progress bar + stats row when ready.

import { useParams, Link } from 'react-router-dom';
import { useBookPolling } from '../hooks/useBookPolling';
import { ChapterList, ContinueLearning } from '../components/tree/ChapterList';
import { IngestionStatusBadge } from '../components/upload/IngestionStatusBadge';
import { LoadingSpinner } from '../components/common/LoadingSpinner';
import type { Book } from '../types/book';

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

interface BookStats {
  totalModules: number;
  startedModules: number;
  totalPages: number;
  totalReadTime: number;
}

function computeBookStats(book: Book): BookStats {
  let totalModules = 0;
  let startedModules = 0;
  let totalPages = 0;
  let totalReadTime = 0;

  for (const chapter of book.chapters) {
    for (const mod of chapter.modules) {
      totalModules += 1;
      if (mod.last_message_at !== null) startedModules += 1;
      totalPages += mod.page_end - mod.page_start + 1;
      totalReadTime += mod.estimated_read_time;
    }
  }

  return { totalModules, startedModules, totalPages, totalReadTime };
}

// ---------------------------------------------------------------------------
// Overall progress section
// ---------------------------------------------------------------------------

function BookProgressSection({ book }: { book: Book }) {
  const { totalModules, startedModules, totalPages, totalReadTime } =
    computeBookStats(book);
  const pct =
    totalModules === 0 ? 0 : Math.round((startedModules / totalModules) * 100);

  return (
    <div className="rounded-xl border border-gray-100 bg-white p-6 shadow-sm">
      {/* Headline */}
      <div className="mb-2 flex items-center justify-between">
        <span className="text-sm font-semibold text-gray-700">
          Overall progress
        </span>
        <span className="text-sm font-semibold text-green-600">{pct}%</span>
      </div>

      {/* Progress bar */}
      <div className="mb-1 h-2 w-full overflow-hidden rounded-full bg-gray-100">
        <div
          className="h-2 rounded-full bg-green-500 transition-all"
          style={{ width: `${pct}%` }}
        />
      </div>
      <p className="mb-5 text-xs text-gray-400">
        {startedModules}&nbsp;of&nbsp;{totalModules}&nbsp;module
        {totalModules !== 1 ? 's' : ''}&nbsp;started
      </p>

      {/* Stats row */}
      <div className="flex divide-x divide-gray-100">
        <div className="flex-1 pr-4 text-center">
          <p className="text-lg font-bold text-gray-800">{totalModules}</p>
          <p className="text-xs text-gray-400">modules</p>
        </div>
        <div className="flex-1 px-4 text-center">
          <p className="text-lg font-bold text-gray-800">{totalPages}</p>
          <p className="text-xs text-gray-400">pages</p>
        </div>
        <div className="flex-1 pl-4 text-center">
          <p className="text-lg font-bold text-gray-800">{totalReadTime}</p>
          <p className="text-xs text-gray-400">min total</p>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export function BookPage() {
  const { bookId } = useParams<{ bookId: string }>();

  const { data: book, isLoading, error } = useBookPolling(bookId ?? '');

  if (!bookId) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p className="text-red-600">Invalid book URL.</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="border-b border-gray-200 bg-white">
        <div className="mx-auto flex max-w-4xl items-center gap-4 px-6 py-4">
          <Link to="/library" className="text-sm text-gray-400 hover:text-gray-700">
            ← Library
          </Link>
          <h1 className="truncate text-lg font-bold text-gray-900">
            {book?.title ?? 'Loading book...'}
          </h1>
        </div>
      </header>

      <main className="mx-auto max-w-2xl px-6 py-10">
        {isLoading && !book && (
          <div className="flex justify-center py-16">
            <LoadingSpinner size="lg" label="Loading book..." />
          </div>
        )}

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-6 text-center">
            <p className="font-medium text-red-700">Failed to load book</p>
            <p className="mt-1 text-sm text-red-500">{error.message}</p>
          </div>
        )}

        {book && (
          <div className="flex flex-col gap-6">
            {/* Title row + status badge */}
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-bold text-gray-900">{book.title}</h2>
              <IngestionStatusBadge
                status={book.status}
                errorMessage={book.error_message}
              />
            </div>

            {/* Ingestion in progress */}
            {(book.status === 'pending' || book.status === 'processing') && (
              <div className="flex flex-col items-center gap-4 rounded-xl border border-gray-100 bg-white p-10">
                <LoadingSpinner size="lg" label="Processing your PDF..." />
                <p className="text-center text-sm text-gray-500">
                  We're extracting the table of contents and building your
                  module tree. This usually takes 1–3 minutes.
                </p>
              </div>
            )}

            {/* Ingestion failed */}
            {book.status === 'failed' && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-6">
                <p className="font-medium text-red-700">Ingestion failed</p>
                {book.error_message && (
                  <p className="mt-1 text-sm text-red-500">
                    {book.error_message}
                  </p>
                )}
              </div>
            )}

            {/* Ready */}
            {book.status === 'ready' && (
              <>
                {book.ingestion_warnings.length > 0 && (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
                    <p className="mb-1 font-medium">Ingestion warnings:</p>
                    <ul className="list-inside list-disc space-y-0.5">
                      {book.ingestion_warnings.map((w, i) => (
                        <li key={i}>{w}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Overall book progress */}
                <BookProgressSection book={book} />

                {/* In-progress modules — renders nothing when empty */}
                <ContinueLearning chapters={book.chapters} />

                {/* Chapter + module tree (collapsible accordions) */}
                <ChapterList chapters={book.chapters} />
              </>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
