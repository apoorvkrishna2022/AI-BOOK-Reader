// Card for a single book in the library grid.
// Shows title, learning progress, status chip, and a three-dot context menu.
// Supports inline rename and inline delete confirmation.
import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { renameBook, deleteBook } from '../../api/books';
import apiClient from '../../api/client';
import type { BookListItem } from '../../types/book';

interface Props {
  book: BookListItem;
  onRefresh: () => void;
}

// Animated indeterminate bar for pending/processing states
function IndeterminateBar() {
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-gray-100">
      <div className="h-full w-2/5 rounded-full bg-blue-500 animate-[slide_1.4s_ease-in-out_infinite]" />
    </div>
  );
}

function LearningProgressBar({ book }: { book: BookListItem }) {
  const { modules_started, modules_completed, module_count } = book;
  const total = module_count ?? 0;
  const started = modules_started ?? 0;
  const completed = modules_completed ?? 0;

  const isFullyCompleted = total > 0 && completed === total;
  const progressPct = total > 0 ? Math.round((started / total) * 100) : 0;

  return (
    <div className="flex flex-col gap-1.5">
      <div className="h-1 w-full overflow-hidden rounded-full bg-gray-100">
        <div
          className="h-full rounded-full bg-blue-500 transition-all duration-500"
          style={{ width: `${progressPct}%` }}
        />
      </div>
      {isFullyCompleted ? (
        <span className="text-xs font-medium text-green-600">Completed</span>
      ) : (
        <span className="text-xs text-gray-400">
          {started}/{total} modules
        </span>
      )}
    </div>
  );
}

type MenuMode = 'idle' | 'rename' | 'delete';

function ThreeDotsIcon() {
  return (
    <svg
      className="h-4 w-4"
      viewBox="0 0 16 16"
      fill="currentColor"
      aria-hidden="true"
    >
      <circle cx="3" cy="8" r="1.5" />
      <circle cx="8" cy="8" r="1.5" />
      <circle cx="13" cy="8" r="1.5" />
    </svg>
  );
}

export function BookCard({ book, onRefresh }: Props) {
  const navigate = useNavigate();
  const isReady = book.status === 'ready';
  const isActive = book.status === 'pending' || book.status === 'processing';
  const isFailed = book.status === 'failed';
  const isExtracted = book.status === 'extracted';

  // Thumbnail: use pre-generated b64 if present, else fetch lazily from endpoint
  const [thumbnailUrl, setThumbnailUrl] = useState<string | null>(
    book.thumbnail_b64 ? `data:image/png;base64,${book.thumbnail_b64}` : null,
  );
  useEffect(() => {
    if (thumbnailUrl) return;
    let blobUrl: string | null = null;
    let cancelled = false;
    apiClient
      .get(`/books/${book.book_id}/thumbnail`, { responseType: 'blob' })
      .then((res) => {
        if (cancelled) return;
        blobUrl = URL.createObjectURL(res.data as Blob);
        setThumbnailUrl(blobUrl);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
      if (blobUrl) URL.revokeObjectURL(blobUrl);
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [book.book_id]);

  const [menuOpen, setMenuOpen] = useState(false);
  const [mode, setMode] = useState<MenuMode>('idle');
  const [renameValue, setRenameValue] = useState(book.title);
  const [renameError, setRenameError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const renameInputRef = useRef<HTMLInputElement>(null);

  // Close dropdown on outside click
  useEffect(() => {
    if (!menuOpen) return;
    function handleOutside(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, [menuOpen]);

  // Focus rename input when switching to rename mode
  useEffect(() => {
    if (mode === 'rename') {
      setRenameValue(book.title);
      setRenameError(null);
      requestAnimationFrame(() => renameInputRef.current?.focus());
    }
  }, [mode, book.title]);

  const handleCardClick = (e: React.MouseEvent) => {
    // Don't navigate if clicking inside the menu area or in a non-idle mode
    if (menuRef.current?.contains(e.target as Node)) return;
    if (mode !== 'idle') return;
    if (isReady) navigate(`/books/${book.book_id}`);
    if (isExtracted) navigate(`/books/${book.book_id}/review`);
  };

  const handleMenuButtonClick = (e: React.MouseEvent) => {
    e.stopPropagation();
    setMenuOpen((prev) => !prev);
  };

  const startRename = () => {
    setMenuOpen(false);
    setMode('rename');
  };

  const startDelete = () => {
    setMenuOpen(false);
    setMode('delete');
  };

  const cancelAction = () => {
    setMode('idle');
    setRenameError(null);
  };

  const commitRename = async () => {
    const trimmed = renameValue.trim();
    if (!trimmed) {
      setRenameError('Title cannot be empty.');
      return;
    }
    if (trimmed === book.title) {
      setMode('idle');
      return;
    }
    setIsSaving(true);
    setRenameError(null);
    try {
      await renameBook(book.book_id, trimmed);
      onRefresh();
      setMode('idle');
    } catch {
      setRenameError('Failed to rename. Please try again.');
    } finally {
      setIsSaving(false);
    }
  };

  const confirmDelete = async () => {
    setIsDeleting(true);
    try {
      await deleteBook(book.book_id);
      onRefresh();
    } catch {
      setMode('idle');
    } finally {
      setIsDeleting(false);
    }
  };

  const handleRenameKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') void commitRename();
    if (e.key === 'Escape') cancelAction();
  };

  // ── Delete confirmation overlay ──────────────────────────────────────────
  if (mode === 'delete') {
    return (
      <div className="flex flex-col gap-3 rounded-xl border border-red-200 bg-white p-5 shadow-sm">
        <p className="text-sm font-medium text-gray-800">Delete this book?</p>
        <p className="text-xs text-gray-500 line-clamp-1">{book.title}</p>
        <div className="flex gap-2 pt-1">
          <button
            onClick={confirmDelete}
            disabled={isDeleting}
            className="flex-1 rounded-lg bg-red-600 py-1.5 text-xs font-medium text-white hover:bg-red-700 disabled:opacity-50"
          >
            {isDeleting ? 'Deleting…' : 'Confirm'}
          </button>
          <button
            onClick={cancelAction}
            disabled={isDeleting}
            className="flex-1 rounded-lg border border-gray-200 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
          >
            Cancel
          </button>
        </div>
      </div>
    );
  }

  // ── Normal card ──────────────────────────────────────────────────────────
  return (
    <div
      onClick={handleCardClick}
      className={[
        'group relative flex flex-col rounded-xl border bg-white shadow-sm transition-all duration-150 overflow-hidden',
        (isReady || isExtracted) && mode === 'idle'
          ? 'cursor-pointer hover:shadow-md hover:border-blue-200'
          : 'cursor-default',
        isFailed ? 'border-red-100' : 'border-gray-200',
      ].join(' ')}
    >
      {/* Thumbnail or placeholder */}
      {thumbnailUrl ? (
        <img
          src={thumbnailUrl}
          alt={book.title}
          className="w-full aspect-[2/3] object-cover object-top rounded-t-xl"
        />
      ) : (
        <div className="w-full aspect-[2/3] rounded-t-xl bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center">
          <svg
            className="h-10 w-10 text-indigo-300"
            viewBox="0 0 64 64"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            aria-hidden="true"
          >
            <rect x="10" y="6" width="38" height="52" rx="3" />
            <path d="M18 18h28M18 26h28M18 34h20" />
            <path d="M10 54c0-2 2-4 6-4h32" strokeLinecap="round" />
          </svg>
        </div>
      )}

      {/* Card content below the thumbnail */}
      <div className="flex flex-col gap-2 p-3">
        {/* Three-dot menu button — visible on hover */}
        <div
          ref={menuRef}
          className="absolute right-3 top-3 z-10"
          onClick={(e) => e.stopPropagation()}
        >
          <button
            onClick={handleMenuButtonClick}
            aria-label="Book options"
            className="rounded-md p-1 text-gray-300 opacity-0 transition-opacity group-hover:opacity-100 hover:bg-gray-100 hover:text-gray-600 focus:opacity-100"
          >
            <ThreeDotsIcon />
          </button>

          {menuOpen && (
            <div className="absolute right-0 top-7 z-20 min-w-[120px] rounded-lg border border-gray-200 bg-white py-1 shadow-lg">
              <button
                onClick={startRename}
                className="flex w-full items-center gap-2 px-3 py-1.5 text-left text-xs text-gray-700 hover:bg-gray-50"
              >
                <svg className="h-3.5 w-3.5 shrink-0" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
                  <path d="M11.5 2.5 13.5 4.5 5 13H3v-2L11.5 2.5Z" />
                </svg>
                Rename
              </button>
              <button
                onClick={startDelete}
                className="flex w-full items-center gap-2 px-3 py-1.5 text-left text-xs text-red-600 hover:bg-red-50"
              >
                <svg className="h-3.5 w-3.5 shrink-0" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
                  <path d="M2 4h12M5 4V2h6v2M6 7v5M10 7v5M3 4l1 9h8l1-9" />
                </svg>
                Delete
              </button>
            </div>
          )}
        </div>

        {/* Title — inline edit when renaming, plain text otherwise */}
        {mode === 'rename' ? (
          <div className="flex flex-col gap-1 pr-5">
            <input
              ref={renameInputRef}
              value={renameValue}
              onChange={(e) => setRenameValue(e.target.value)}
              onKeyDown={handleRenameKeyDown}
              onBlur={() => void commitRename()}
              disabled={isSaving}
              className="w-full rounded-md border border-blue-300 px-2 py-1 text-sm font-semibold text-gray-900 outline-none ring-1 ring-blue-300 focus:ring-blue-500 disabled:opacity-50"
              aria-label="Rename book"
            />
            {renameError && (
              <p className="text-xs text-red-500">{renameError}</p>
            )}
            <p className="text-xs text-gray-400">Enter to save, Esc to cancel</p>
          </div>
        ) : (
          <h3 className="pr-5 text-xs font-semibold leading-snug text-gray-900 line-clamp-2">
            {book.title}
          </h3>
        )}

        {/* Status chip — only for non-ready states */}
        {(isActive || isFailed || isExtracted) && (
          <div className="flex items-center gap-2">
            <span
              className={[
                'inline-flex shrink-0 items-center rounded-full px-2 py-0.5 text-xs font-medium',
                isFailed
                  ? 'bg-red-50 text-red-600'
                  : isExtracted
                  ? 'bg-amber-50 text-amber-700'
                  : 'bg-blue-50 text-blue-600',
              ].join(' ')}
            >
              {isFailed
                ? 'Failed'
                : isExtracted
                ? 'Awaiting Review'
                : book.status === 'pending'
                ? 'Queued'
                : 'Processing…'}
            </span>
          </div>
        )}

        {/* Error message */}
        {isFailed && book.error_message && (
          <p className="text-xs text-red-500 line-clamp-2">{book.error_message}</p>
        )}

        {/* Progress bar */}
        {isActive && <IndeterminateBar />}
        {isExtracted && (
          <div className="h-1.5 w-full rounded-full bg-amber-200">
            <div className="h-full w-full rounded-full bg-amber-400 opacity-50" />
          </div>
        )}
        {isReady && <LearningProgressBar book={book} />}
        {isFailed && (
          <div className="h-1.5 w-full rounded-full bg-red-200" />
        )}

        {/* Review Structure link for extracted books */}
        {isExtracted && (
          <button
            onClick={(e) => {
              e.stopPropagation();
              navigate(`/books/${book.book_id}/review`);
            }}
            className="self-start rounded-md bg-amber-500 px-2 py-1 text-xs font-medium text-white hover:bg-amber-600"
          >
            Review Structure
          </button>
        )}
      </div>
    </div>
  );
}
