// Split-panel TOC review page.
// Left: full scrollable PDF with jump-to-page.
// Right: chapter/section editor.
// Route: /books/:bookId/review
import { useEffect, useState, useCallback } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { getBookModules, processBook, deleteBook } from '../api/books';
import { useBookStructure } from '../hooks/useBookStructure';
import { StructureEditor } from '../components/structure/StructureEditor';
import { FullPdfViewer } from '../components/structure/FullPdfViewer';
import { LoadingSpinner } from '../components/common/LoadingSpinner';
import type { BookStatus } from '../types/book';

const POLL_INTERVAL_MS = 2000;

function ConfidenceBadge({ extractionMethod, confidence }: { extractionMethod: string; confidence: number }) {
  const pct = Math.round(confidence * 100);
  const isLow = confidence < 0.6;
  return (
    <span
      className={[
        'inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium',
        isLow ? 'bg-amber-100 text-amber-700' : 'bg-green-100 text-green-700',
      ].join(' ')}
      title={`Extraction method: ${extractionMethod}`}
    >
      {isLow ? `AI-inferred (low confidence: ${pct}%)` : `Auto-extracted (confidence: ${pct}%)`}
    </span>
  );
}

export function StructureReviewPage() {
  const { bookId } = useParams<{ bookId: string }>();
  const navigate = useNavigate();

  const [bookTitle, setBookTitle] = useState('');
  const [bookStatus, setBookStatus] = useState<BookStatus | null>(null);
  const [bookError, setBookError] = useState<string | null>(null);
  const [pollError, setPollError] = useState<string | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [processError, setProcessError] = useState<string | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const resolvedBookId = bookId ?? '';

  const poll = useCallback(async () => {
    if (!resolvedBookId) return;
    try {
      const book = await getBookModules(resolvedBookId);
      setBookTitle(book.title);
      setBookStatus(book.status);
      setBookError(book.error_message);
      setPollError(null);
    } catch (err: unknown) {
      setPollError(err instanceof Error ? err.message : 'Failed to fetch book status.');
    }
  }, [resolvedBookId]);

  useEffect(() => {
    if (!resolvedBookId) return;
    void poll();
    const id = setInterval(() => {
      if (bookStatus === 'extracted' || bookStatus === 'failed') return;
      void poll();
    }, POLL_INTERVAL_MS);
    return () => clearInterval(id);
  }, [poll, resolvedBookId, bookStatus]);

  const structureHook = useBookStructure(bookStatus === 'extracted' ? resolvedBookId : '');

  const handleProcessBook = async () => {
    setProcessError(null);
    if (structureHook.isDirty) {
      const saveErrors = await structureHook.save();
      if (saveErrors.length > 0) { setProcessError(saveErrors[0]); return; }
    }
    if (structureHook.validationErrors.length > 0) {
      setProcessError('Fix validation errors before processing.');
      return;
    }
    setIsProcessing(true);
    try {
      await processBook(resolvedBookId);
      navigate(`/books/${resolvedBookId}`);
    } catch (err: unknown) {
      setProcessError(err instanceof Error ? err.message : 'Failed to start processing.');
    } finally {
      setIsProcessing(false);
    }
  };

  const handleDeleteBook = async () => {
    setIsDeleting(true);
    try {
      await deleteBook(resolvedBookId);
      navigate('/library');
    } catch (err: unknown) {
      setProcessError(err instanceof Error ? err.message : 'Failed to delete book.');
      setIsDeleting(false);
    }
  };

  if (!bookId) {
    return <div className="flex min-h-screen items-center justify-center"><p className="text-red-600">Invalid book URL.</p></div>;
  }

  const isWaiting = !bookStatus || bookStatus === 'pending' || bookStatus === 'processing';
  const isExtracted = bookStatus === 'extracted';
  const isFailed = bookStatus === 'failed';
  const processDisabled = isProcessing || structureHook.isSaving || structureHook.validationErrors.length > 0 || structureHook.isLoading;
  const totalPages = structureHook.structure?.total_pages ?? 0;
  const isManual = structureHook.structure?.extraction_method === 'manual';

  return (
    <div className="flex h-screen flex-col bg-gray-50">
      {/* Header */}
      <header className="shrink-0 border-b border-gray-200 bg-white">
        <div className="flex items-center gap-4 px-6 py-3">
          <Link to="/library" className="text-sm text-gray-400 hover:text-gray-700">
            ← Back to Library
          </Link>
          <h1 className="flex-1 truncate text-base font-bold text-gray-900">
            {bookTitle || 'Review Table of Contents'}
          </h1>
          {isExtracted && structureHook.structure && (
            <ConfidenceBadge
              extractionMethod={structureHook.structure.extraction_method}
              confidence={structureHook.structure.confidence}
            />
          )}
        </div>
      </header>

      {/* Body */}
      <div className="flex min-h-0 flex-1">
        {/* ── Waiting ── */}
        {isWaiting && (
          <div className="flex flex-1 flex-col items-center justify-center gap-4">
            {pollError && (
              <p className="text-sm text-red-600">{pollError}</p>
            )}
            <LoadingSpinner size="lg" label="Extracting table of contents…" />
            <p className="text-center text-sm text-gray-500">
              Analysing your PDF. This usually takes under a minute.
            </p>
          </div>
        )}

        {/* ── Failed ── */}
        {isFailed && (
          <div className="flex flex-1 items-center justify-center p-8">
            <div className="max-w-sm rounded-xl border border-red-200 bg-red-50 p-6">
              <p className="mb-1 font-medium text-red-700">Extraction failed</p>
              {bookError && <p className="mb-4 text-sm text-red-500">{bookError}</p>}
              <button
                onClick={handleDeleteBook}
                disabled={isDeleting}
                className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50"
              >
                {isDeleting ? 'Deleting…' : 'Delete Book'}
              </button>
            </div>
          </div>
        )}

        {/* ── Split panel (extracted) ── */}
        {isExtracted && (
          <>
            {/* Left: PDF viewer */}
            <div className="flex w-1/2 flex-col border-r border-gray-200 bg-white">
              {totalPages > 0 ? (
                <FullPdfViewer bookId={resolvedBookId} totalPages={totalPages} />
              ) : (
                <div className="flex flex-1 items-center justify-center text-sm text-gray-400">
                  PDF preview loading…
                </div>
              )}
            </div>

            {/* Right: editor */}
            <div className="flex w-1/2 flex-col overflow-y-auto">
              <div className="flex-1 px-6 py-5">
                {/* Metadata strip */}
                {structureHook.structure && (
                  <div className="mb-4 flex flex-wrap gap-4 rounded-lg border border-gray-100 bg-white px-4 py-3 text-xs text-gray-500">
                    {structureHook.structure.author && (
                      <span>Author: <strong className="text-gray-700">{structureHook.structure.author}</strong></span>
                    )}
                    <span>Pages: <strong className="text-gray-700">{structureHook.structure.total_pages}</strong></span>
                    <span>Chapters: <strong className="text-gray-700">{structureHook.structure.chapters.length}</strong></span>
                  </div>
                )}

                {/* Manual-mode callout */}
                {isManual && (
                  <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
                    <p className="font-medium">No table of contents found</p>
                    <p className="mt-1">
                      This PDF has no embedded TOC. Use the PDF on the left to identify your chapters and fill in the structure below.
                    </p>
                  </div>
                )}

                {structureHook.isLoading && (
                  <div className="flex justify-center py-10">
                    <LoadingSpinner size="md" label="Loading structure…" />
                  </div>
                )}

                {structureHook.error && (
                  <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
                    {structureHook.error}
                  </div>
                )}

                {!structureHook.isLoading && !structureHook.error && (
                  <StructureEditor
                    {...structureHook}
                    totalPages={totalPages || 9999}
                  />
                )}

                {processError && (
                  <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                    {processError}
                  </div>
                )}
              </div>
            </div>
          </>
        )}
      </div>

      {/* Sticky footer */}
      {isExtracted && (
        <div className="shrink-0 border-t border-gray-200 bg-white px-6 py-3 flex items-center gap-3 shadow-md">
          {structureHook.isDirty && (
            <button
              onClick={structureHook.reset}
              disabled={structureHook.isSaving}
              className="rounded-lg border border-gray-200 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
            >
              Discard changes
            </button>
          )}
          {structureHook.isSaving && (
            <span className="text-xs text-blue-600">Saving…</span>
          )}
          {structureHook.isDirty && !structureHook.isSaving && (
            <span className="text-xs text-amber-600">Unsaved changes</span>
          )}
          <div className="flex-1" />
          <button
            onClick={handleProcessBook}
            disabled={processDisabled}
            className="rounded-lg bg-blue-600 px-5 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isProcessing ? 'Processing…' : 'Process Book'}
          </button>
        </div>
      )}
    </div>
  );
}
