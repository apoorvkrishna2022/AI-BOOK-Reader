// Renders a single conversation turn.
// User: right-aligned blue bubble, plain text.
// Assistant/synthetic: left-aligned gray bubble, full Markdown + LaTeX rendering.

import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import rehypeHighlight from 'rehype-highlight';
import type { ConversationTurn } from '../../types/module';
import { formatTimestamp } from '../../lib/time';
import { TutorIcon } from './TutorIcon';

interface MessageBubbleProps {
  turn: ConversationTurn;
}

// Cast to any[] so react-markdown's Pluggable[] accepts the tuple without
// TypeScript complaining about the readonly constraint.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const REMARK_PLUGINS: any[] = [remarkMath];
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const REHYPE_PLUGINS: any[] = [rehypeKatex, rehypeHighlight];

function UserBubble({ turn }: { turn: ConversationTurn }) {
  return (
    <div className="flex justify-end">
      <div className="max-w-[85%]">
        <div
          className="rounded-2xl rounded-br-sm bg-blue-600 px-4 py-2.5 text-sm leading-relaxed text-white shadow-sm"
          style={{ wordBreak: 'break-word' }}
        >
          {turn.content}
        </div>
        <p className="mt-1 text-right text-xs text-gray-400">
          {formatTimestamp(turn.timestamp)}
        </p>
      </div>
    </div>
  );
}

function AssistantBubble({ turn }: { turn: ConversationTurn }) {
  const isSynthetic = turn.is_synthetic_opening || turn.is_recap;

  const bubbleClass = [
    'rounded-2xl rounded-tl-sm px-4 py-3 text-sm shadow-sm',
    isSynthetic
      ? 'border border-indigo-100 bg-indigo-50 text-indigo-900'
      : 'bg-gray-100 text-gray-900',
  ].join(' ');

  return (
    <div className="flex justify-start">
      <div className="max-w-[85%]">
        {isSynthetic && (
          <div className="mb-1.5 flex items-center gap-1.5">
            <TutorIcon size={12} className="text-indigo-500" />
            <span className="text-xs font-semibold tracking-wide text-indigo-500 uppercase">
              Tutor
            </span>
          </div>
        )}
        <div className={bubbleClass}>
          <div className="md-prose">
            <ReactMarkdown
              remarkPlugins={REMARK_PLUGINS}
              rehypePlugins={REHYPE_PLUGINS}
            >
              {turn.content}
            </ReactMarkdown>
          </div>
        </div>
        <p className="mt-1 text-xs text-gray-400">
          {formatTimestamp(turn.timestamp)}
        </p>
      </div>
    </div>
  );
}

export function MessageBubble({ turn }: MessageBubbleProps) {
  if (turn.role === 'user') {
    return <UserBubble turn={turn} />;
  }
  return <AssistantBubble turn={turn} />;
}
