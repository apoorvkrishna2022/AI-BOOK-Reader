// Manages local conversation state for the module chat panel.
// Initialized from module.conversation_history (source of truth is the backend).
// Exposes sendMessage() which handles optimistic UI, API call, and rollback on error.

import { useState, useCallback, useEffect, useRef } from 'react';
import { useMutation } from '@tanstack/react-query';
import { postMessage } from '../api/modules';
import type { ConversationTurn } from '../types/module';
import { extractErrorMessage } from '../lib/envelope';

interface UseChatOptions {
  moduleId: string;
  initialHistory: ConversationTurn[];
  onError?: (message: string) => void;
}

interface UseChatReturn {
  messages: ConversationTurn[];
  isThinking: boolean;
  sendMessage: (content: string) => Promise<void>;
}

export function useChat({ moduleId, initialHistory, onError }: UseChatOptions): UseChatReturn {
  const [messages, setMessages] = useState<ConversationTurn[]>([]);
  // Tracks whether we've loaded history for the current moduleId
  const initializedForModule = useRef<string | null>(null);

  // Sync history from backend when module data first arrives.
  // Uses a ref to avoid re-initializing after the user starts sending new messages.
  useEffect(() => {
    if (initializedForModule.current !== moduleId) {
      // Module changed — always reset
      setMessages(initialHistory);
      // Only mark as initialized once we have real data (avoids locking on empty loading state)
      if (initialHistory.length > 0) {
        initializedForModule.current = moduleId;
      }
    } else if (initializedForModule.current === null && initialHistory.length > 0) {
      // First load completed
      setMessages(initialHistory);
      initializedForModule.current = moduleId;
    }
  }, [moduleId, initialHistory]);
  const [isThinking, setIsThinking] = useState(false);

  const mutation = useMutation({
    mutationFn: (content: string) => postMessage(moduleId, content),
  });

  const sendMessage = useCallback(
    async (content: string) => {
      if (!content.trim()) return;

      // Optimistic user turn — create new array (immutable pattern)
      const userTurn: ConversationTurn = {
        role: 'user',
        content,
        timestamp: new Date().toISOString(),
        is_synthetic_opening: false,
        is_recap: false,
      };

      setMessages((prev) => [...prev, userTurn]);
      setIsThinking(true);

      try {
        const response = await mutation.mutateAsync(content);

        const assistantTurn: ConversationTurn = {
          role: 'assistant',
          content: response.content,
          timestamp: response.timestamp,
          is_synthetic_opening: false,
          is_recap: false,
        };

        // Append assistant response (immutable — new array)
        setMessages((prev) => [...prev, assistantTurn]);
      } catch (err) {
        // Roll back the optimistic user turn on error
        setMessages((prev) => prev.filter((m) => m !== userTurn));
        const message = extractErrorMessage(err, 'Failed to send message. Please try again.');
        onError?.(message);
      } finally {
        setIsThinking(false);
      }
    },
    [moduleId, mutation, onError],
  );

  return { messages, isThinking, sendMessage };
}
