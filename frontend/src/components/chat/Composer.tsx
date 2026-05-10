// Message input box with send button. Sits at the bottom of the chat panel.
// Enter to send, Shift+Enter for newline. Textarea auto-expands up to 6 rows.

import { useState, useCallback, useRef, useEffect } from 'react';
import type { KeyboardEvent, ChangeEvent } from 'react';

interface ComposerProps {
  onSend: (content: string) => void;
  isDisabled?: boolean;
}

const MAX_LENGTH = 2000;
const MAX_ROWS = 6;
const LINE_HEIGHT_PX = 20;
const PADDING_PX = 20; // top + bottom padding inside textarea

function SendIcon() {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 16 16"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <path
        d="M8 13V3M8 3L4 7M8 3L12 7"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function Composer({ onSend, isDisabled = false }: ComposerProps) {
  const [value, setValue] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-resize textarea up to MAX_ROWS
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    const maxHeight = MAX_ROWS * LINE_HEIGHT_PX + PADDING_PX;
    el.style.height = `${Math.min(el.scrollHeight, maxHeight)}px`;
  }, [value]);

  const handleChange = useCallback((e: ChangeEvent<HTMLTextAreaElement>) => {
    setValue(e.target.value);
  }, []);

  const handleSend = useCallback(() => {
    const trimmed = value.trim();
    if (!trimmed || isDisabled || trimmed.length > MAX_LENGTH) return;
    onSend(trimmed);
    setValue('');
  }, [value, isDisabled, onSend]);

  const handleKeyDown = useCallback(
    (e: KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        handleSend();
      }
    },
    [handleSend],
  );

  const remaining = MAX_LENGTH - value.length;
  const isOverLimit = remaining < 0;
  const canSend = !isDisabled && value.trim().length > 0 && !isOverLimit;

  return (
    <div className="shrink-0 border-t border-gray-200 bg-white px-4 py-3">
      <div
        className={[
          'flex items-end gap-2 rounded-2xl border bg-white px-4 py-2.5 shadow-sm transition-colors',
          isDisabled ? 'border-gray-200' : 'border-gray-300 focus-within:border-blue-400 focus-within:shadow-md',
        ].join(' ')}
      >
        <textarea
          ref={textareaRef}
          className="flex-1 resize-none bg-transparent text-sm text-gray-800 placeholder-gray-400 focus:outline-none"
          style={{ lineHeight: `${LINE_HEIGHT_PX}px`, minHeight: `${LINE_HEIGHT_PX}px` }}
          rows={1}
          placeholder="Message your tutor..."
          value={value}
          onChange={handleChange}
          onKeyDown={handleKeyDown}
          disabled={isDisabled}
          maxLength={MAX_LENGTH + 1}
          aria-label="Message input"
        />
        <button
          onClick={handleSend}
          disabled={!canSend}
          className={[
            'shrink-0 flex h-8 w-8 items-center justify-center rounded-full transition-colors',
            canSend
              ? 'bg-blue-600 text-white hover:bg-blue-700 cursor-pointer'
              : 'bg-gray-200 text-gray-400 cursor-not-allowed',
          ].join(' ')}
          aria-label="Send message"
        >
          <SendIcon />
        </button>
      </div>
      {isOverLimit && (
        <p className="mt-1.5 text-xs text-red-500">
          Message too long — {Math.abs(remaining)} characters over the {MAX_LENGTH.toLocaleString()} limit.
        </p>
      )}
    </div>
  );
}
