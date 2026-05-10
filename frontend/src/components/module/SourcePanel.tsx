// Left panel of module view: summary, key concepts, and PDF pages.
import type { Module } from '../../types/module';
import { NonTextBanner } from './NonTextBanner';
import { PdfPageViewer } from './PdfPageViewer';

interface SourcePanelProps {
  module: Module;
}

export function SourcePanel({ module }: SourcePanelProps) {
  return (
    <div className="flex h-full flex-col gap-5 overflow-y-auto p-6">
      <NonTextBanner show={module.has_non_text_content} />

      <section>
        <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-gray-400">
          Overview
        </h2>
        <p className="text-sm leading-relaxed text-gray-700 whitespace-pre-wrap">
          {module.summary}
        </p>
      </section>

      {module.key_concepts.length > 0 && (
        <section>
          <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-gray-400">
            Key Concepts
          </h2>
          <div className="flex flex-wrap gap-2">
            {module.key_concepts.map((concept) => (
              <span
                key={concept}
                className="rounded-full bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700 border border-blue-100"
              >
                {concept}
              </span>
            ))}
          </div>
        </section>
      )}

      <section>
        <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-gray-400">
          Pages {module.page_start}–{module.page_end}
        </h2>
        <PdfPageViewer
          bookId={module.book_id}
          pageStart={module.page_start}
          pageEnd={module.page_end}
        />
      </section>
    </div>
  );
}
