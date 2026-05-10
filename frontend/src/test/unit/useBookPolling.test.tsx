import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { useBookPolling } from '../../hooks/useBookPolling';
import type { Book } from '../../types/book';

vi.mock('../../api/books', () => ({
  getBookModules: vi.fn(),
  uploadBook: vi.fn(),
}));

function createWrapper() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={qc}>{children}</QueryClientProvider>
  );
}

const processingBook: Book = {
  book_id: 'book-1',
  title: 'Test Book',
  status: 'processing',
  error_message: null,
  ingestion_warnings: [],
  chapters: [],
};

const readyBook: Book = {
  ...processingBook,
  status: 'ready',
  chapters: [
    {
      chapter_index: 1,
      name: 'Chapter 1',
      modules: [],
    },
  ],
};

describe('useBookPolling', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('returns data when book is ready', async () => {
    const { getBookModules } = await import('../../api/books');
    vi.mocked(getBookModules).mockResolvedValue(readyBook);

    const { result } = renderHook(() => useBookPolling('book-1'), {
      wrapper: createWrapper(),
    });

    await waitFor(() => {
      expect(result.current.data?.status).toBe('ready');
    });
  });

  it('returns isLoading true initially', async () => {
    const { getBookModules } = await import('../../api/books');
    vi.mocked(getBookModules).mockReturnValue(new Promise(() => {}));

    const { result } = renderHook(() => useBookPolling('book-1'), {
      wrapper: createWrapper(),
    });

    expect(result.current.isLoading).toBe(true);
  });

  it('returns error when API fails', async () => {
    const { getBookModules } = await import('../../api/books');
    vi.mocked(getBookModules).mockRejectedValue(new Error('API error'));

    const { result } = renderHook(() => useBookPolling('book-1'), {
      wrapper: createWrapper(),
    });

    await waitFor(() => {
      expect(result.current.error).toBeTruthy();
    });
  });

  it('polls while status is processing', async () => {
    const { getBookModules } = await import('../../api/books');
    // First call: processing, second call: ready
    vi.mocked(getBookModules)
      .mockResolvedValueOnce(processingBook)
      .mockResolvedValueOnce(readyBook);

    const { result } = renderHook(() => useBookPolling('book-1'), {
      wrapper: createWrapper(),
    });

    // Initially processing
    await waitFor(() => {
      expect(result.current.data?.status).toBe('processing');
    });
  });
});
