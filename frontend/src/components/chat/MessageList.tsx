// Renders full conversation history with auto-scroll.
// Groups messages with visual spacing; shows a time divider when there is
// more than 10 minutes between consecutive turns.

import { useEffect, useRef } from 'react';
import type { ConversationTurn } from '../../types/module';
import { MessageBubble } from './MessageBubble';
import { ThinkingIndicator } from './ThinkingIndicator';

interface MessageListProps {
  messages: ConversationTurn[];
  isThinking: boolean;
}

const TIME_GAP_THRESHOLD_MS = 10 * 60 * 1000; // 10 minutes

function hasLargeTimeGap(prev: ConversationTurn, curr: ConversationTurn): boolean {
  try {
    const prevTime = new Date(prev.timestamp).getTime();
    const currTime = new Date(curr.timestamp).getTime();
    return currTime - prevTime > TIME_GAP_THRESHOLD_MS;
  } catch {
    return false;
  }
}

function formatDividerLabel(iso: string): string {
  try {
    return new Date(iso).toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return '';
  }
}

function TimeDivider({ timestamp }: { timestamp: string }) {
  return (
    <div className="flex items-center gap-3 py-1">
      <div className="h-px flex-1 bg-gray-200" />
      <span className="shrink-0 text-xs text-gray-400">
        {formatDividerLabel(timestamp)}
      </span>
      <div className="h-px flex-1 bg-gray-200" />
    </div>
  );
}

export function MessageList({ messages, isThinking }: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isThinking]);

  return (
    <div
      className="flex flex-1 flex-col overflow-y-auto bg-[#f9fafb] px-4 py-6"
      role="log"
      aria-label="Conversation"
    >
      <div className="flex flex-col gap-2">
        {messages.map((turn, idx) => {
          const prevTurn = messages[idx - 1];
          const roleChanged = prevTurn !== undefined && prevTurn.role !== turn.role;
          const showTimeDivider =
            prevTurn !== undefined && hasLargeTimeGap(prevTurn, turn);

          return (
            <div
              key={`${turn.timestamp}-${idx}`}
              className={roleChanged ? 'mt-3' : ''}
            >
              {showTimeDivider && <TimeDivider timestamp={turn.timestamp} />}
              <MessageBubble turn={turn} />
            </div>
          );
        })}

        {isThinking && (
          <div className="mt-3">
            <ThinkingIndicator />
          </div>
        )}
      </div>

      <div ref={bottomRef} />
    </div>
  );
}
