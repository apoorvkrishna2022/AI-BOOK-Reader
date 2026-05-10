// Read-only display of AI-generated notes with full markdown + LaTeX rendering.
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import type { Notes } from '../../types/notes';
import { formatTimestamp } from '../../lib/time';

const REMARK_PLUGINS = [remarkMath] as any[];
const REHYPE_PLUGINS = [rehypeKatex] as any[];

interface NotesViewProps {
  notes: Notes | null;
  isLoading: boolean;
  isGenerating: boolean;
  onGenerate: () => void;
}

function MarkdownBlock({ content }: { content: string }) {
  return (
    <div className="md-prose text-sm leading-relaxed text-gray-700">
      <ReactMarkdown remarkPlugins={REMARK_PLUGINS} rehypePlugins={REHYPE_PLUGINS}>
        {content}
      </ReactMarkdown>
    </div>
  );
}

export function NotesView({ notes, isLoading, isGenerating, onGenerate }: NotesViewProps) {
  if (isLoading) {
    return <p className="text-sm text-gray-400 italic">Loading notes...</p>;
  }

  if (!notes?.ai_generated) {
    return (
      <div className="flex flex-col gap-4">
        <p className="text-sm text-gray-400 italic">
          {isGenerating
            ? 'Generating your notes — this takes about 15 seconds...'
            : 'No notes yet. Generate them from your conversation so far.'}
        </p>
        <button
          onClick={onGenerate}
          disabled={isGenerating}
          className={[
            'self-start rounded-lg px-4 py-2 text-sm font-medium transition-colors',
            isGenerating
              ? 'cursor-not-allowed bg-gray-100 text-gray-400'
              : 'bg-blue-600 text-white hover:bg-blue-700',
          ].join(' ')}
        >
          {isGenerating ? (
            <span className="flex items-center gap-2">
              <svg className="h-4 w-4 animate-spin" viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
              </svg>
              Generating...
            </span>
          ) : (
            'Generate Notes'
          )}
        </button>
      </div>
    );
  }

  const { ai_generated } = notes;

  return (
    <div className="flex flex-col gap-5">
      <div className="flex items-start justify-between gap-4">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-gray-400">
          AI Summary
        </h3>
        <button
          onClick={onGenerate}
          disabled={isGenerating}
          title="Refresh notes from latest conversation"
          className="shrink-0 rounded px-2 py-1 text-xs text-gray-400 hover:bg-gray-100 hover:text-gray-600 disabled:opacity-40 transition-colors"
        >
          {isGenerating ? 'Updating...' : '↻ Refresh'}
        </button>
      </div>

      <MarkdownBlock content={ai_generated.summary} />
      <p className="text-xs text-gray-400">
        Generated {formatTimestamp(ai_generated.generated_at)} · {ai_generated.model}
      </p>

      {ai_generated.notable_questions.length > 0 && (
        <div>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-gray-400">
            Notable Questions
          </h3>
          <ul className="flex flex-col gap-2">
            {ai_generated.notable_questions.map((q, i) => (
              <li key={i} className="flex gap-2 text-sm">
                <span className="mt-0.5 text-gray-300 shrink-0">{i + 1}.</span>
                <MarkdownBlock content={q} />
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
