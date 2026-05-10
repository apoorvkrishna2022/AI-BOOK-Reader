// Renders a range of PDF pages for a module, using react-pdf (pdf.js).
// Fetches the PDF blob through the auth-gated API client so the JWT is sent.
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
  pageStart: number;
  pageEnd: number;
}

export function PdfPageViewer({ bookId, pageStart, pageEnd }: Props) {
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const [fetchError, setFetchError] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const [containerWidth, setContainerWidth] = useState(600);

  // Track container width for responsive page rendering
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => {
      setContainerWidth(entry.contentRect.width);
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  // Fetch PDF blob via auth-gated API, create object URL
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

  const pages = Array.from(
    { length: Math.max(1, pageEnd - pageStart + 1) },
    (_, i) => pageStart + i,
  );

  if (fetchError) {
    return (
      <p className="text-sm text-red-500 py-4">
        Failed to load PDF. Please refresh the page.
      </p>
    );
  }

  if (!pdfUrl) {
    return (
      <div className="flex items-center justify-center h-40 text-sm text-gray-400">
        Loading PDF pages…
      </div>
    );
  }

  return (
    <div ref={containerRef} className="flex flex-col gap-4">
      <Document
        file={pdfUrl}
        loading={
          <div className="flex items-center justify-center h-40 text-sm text-gray-400">
            Rendering pages…
          </div>
        }
        error={
          <p className="text-sm text-red-500 py-4">Failed to render PDF.</p>
        }
      >
        {pages.map((pageNum) => (
          <div
            key={pageNum}
            className="border border-gray-200 rounded-lg overflow-hidden shadow-sm"
          >
            <Page
              pageNumber={pageNum}
              width={containerWidth || 600}
              renderTextLayer={false}
              renderAnnotationLayer={false}
            />
          </div>
        ))}
      </Document>
    </div>
  );
}
