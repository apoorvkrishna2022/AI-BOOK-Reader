// Polls GET /books/{id}/modules via TanStack Query.
// refetchInterval is active when status is 'pending' or 'processing'; stops on 'ready' or 'failed'.

import { useQuery } from '@tanstack/react-query';
import { getBookModules } from '../api/books';
import type { Book } from '../types/book';

const POLL_INTERVAL_MS = Number(import.meta.env.VITE_BOOK_POLL_INTERVAL_MS ?? 3000);

function shouldPoll(book: Book | undefined): number | false {
  if (!book) return POLL_INTERVAL_MS;
  if (book.status === 'pending' || book.status === 'processing') return POLL_INTERVAL_MS;
  return false;
}

export function useBookPolling(bookId: string) {
  return useQuery<Book, Error>({
    queryKey: ['book', bookId],
    queryFn: () => getBookModules(bookId),
    refetchInterval: (query) => shouldPoll(query.state.data),
    staleTime: 0,
    enabled: Boolean(bookId),
  });
}
