// Full-book PDF viewer for the TOC review screen.
// Renders all pages, supports jump-to-page, page numbers shown between pages.
import { useState, useEffect, useRef } from 'react';
import { Document, Page, pdfjs } from 'react-pdf';
import 'react-pdf/dist/Page/AnnotationLayer.css';
import 'react-pdf/dist/Page/TextLayer.css';
import apiClient from '../../api/client';

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url,
).toString();

interface Props {
  bookId: string;
  totalPages: number;
}

export function FullPdfViewer({ bookId, totalPages }: Props) {
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const [fetchError, setFetchError] = useState(false);
  const [jumpInput, setJumpInput] = useState('');
  const containerRef = useRef<HTMLDivElement>(null);
  const [containerWidth, setContainerWidth] = useState(520);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => {
      setContainerWidth(entry.contentRect.width);
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;
    setPdfUrl(null);
    setFetchError(false);

    apiClient
      .get(`/books/${bookId}/pdf`, { responseType: 'blob' })
      .then((res) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(res.data as Blob);
        setPdfUrl(objectUrl);
      })
      .catch(() => {
        if (active) setFetchError(true);
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [bookId]);

  const jumpToPage = () => {
    const n = parseInt(jumpInput, 10);
    if (!isNaN(n) && n >= 1 && n <= totalPages) {
      document.getElementById(`pdf-page-${bookId}-${n}`)?.scrollIntoView({ behavior: 'smooth' });
    }
  };

  const handleJumpKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') jumpToPage();
  };

  const pages = Array.from({ length: Math.max(1, totalPages) }, (_, i) => i + 1);

  return (
    <div className="flex h-full flex-col">
      {/* Jump to page bar */}
      <div className="flex shrink-0 items-center gap-2 border-b border-gray-200 bg-white px-4 py-2">
        <span className="text-xs text-gray-500">Jump to page</span>
        <input
          type="number"
          min={1}
          max={totalPages}
          value={jumpInput}
          onChange={(e) => setJumpInput(e.target.value)}
          onKeyDown={handleJumpKeyDown}
          placeholder="e.g. 42"
          className="w-20 rounded-md border border-gray-200 px-2 py-1 text-xs outline-none focus:ring-1 focus:ring-blue-400"
        />
        <button
          onClick={jumpToPage}
          className="rounded-md bg-gray-100 px-2 py-1 text-xs font-medium text-gray-700 hover:bg-gray-200"
        >
          Go
        </button>
        <span className="ml-auto text-xs text-gray-400">{totalPages} pages</span>
      </div>

      {/* Scrollable PDF area */}
      <div ref={containerRef} className="flex-1 overflow-y-auto px-4 py-4">
        {fetchError && (
          <p className="py-8 text-center text-sm text-red-500">Failed to load PDF.</p>
        )}

        {!fetchError && !pdfUrl && (
          <div className="flex items-center justify-center py-16 text-sm text-gray-400">
            Loading PDF…
          </div>
        )}

        {pdfUrl && (
          <Document
            file={pdfUrl}
            loading={
              <div className="flex items-center justify-center py-16 text-sm text-gray-400">
                Rendering pages…
              </div>
            }
            error={<p className="py-4 text-center text-sm text-red-500">Failed to render PDF.</p>}
          >
            <div className="flex flex-col gap-3">
              {pages.map((pageNum) => (
                <div key={pageNum} id={`pdf-page-${bookId}-${pageNum}`}>
                  <div className="mb-1 text-right text-xs text-gray-400">p. {pageNum}</div>
                  <div className="overflow-hidden rounded-lg border border-gray-200 shadow-sm">
                    <Page
                      pageNumber={pageNum}
                      width={containerWidth ? containerWidth - 16 : 500}
                      renderTextLayer={false}
                      renderAnnotationLayer={false}
                    />
                  </div>
                </div>
              ))}
            </div>
          </Document>
        )}
      </div>
    </div>
  );
}
