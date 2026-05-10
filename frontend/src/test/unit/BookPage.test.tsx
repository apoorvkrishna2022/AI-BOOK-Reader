import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BookPage } from '../../pages/BookPage';
import { AuthContext } from '../../auth/AuthProvider';
import type { AuthContextValue } from '../../auth/AuthProvider';
import type { Book } from '../../types/book';

vi.mock('../../api/books', () => ({
  getBookModules: vi.fn(),
  uploadBook: vi.fn(),
}));

const mockAuthValue: AuthContextValue = {
  user: { student_id: 'student-1', email: 'test@example.com' },
  token: 'test-token',
  isAuthenticated: true,
  login: vi.fn(),
  logout: vi.fn(),
};

function renderBookPage(bookId = 'book-1') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <AuthContext.Provider value={mockAuthValue}>
        <MemoryRouter initialEntries={[`/books/${bookId}`]}>
          <Routes>
            <Route path="/books/:bookId" element={<BookPage />} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    </QueryClientProvider>,
  );
}

describe('BookPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('shows loading spinner on initial fetch', async () => {
    const { getBookModules } = await import('../../api/books');
    vi.mocked(getBookModules).mockReturnValue(new Promise(() => {}));

    renderBookPage();
    expect(screen.getByRole('status')).toBeTruthy();
  });

  it('renders book title and module tree when ready', async () => {
    const { getBookModules } = await import('../../api/books');
    const mockBook: Book = {
      book_id: 'book-1',
      title: 'Physics Textbook',
      status: 'ready',
      error_message: null,
      ingestion_warnings: [],
      chapters: [
        {
          chapter_index: 1,
          name: 'Chapter 1: Motion',
          modules: [
            {
              module_id: 'mod-1',
              title: '1.1 Reference Frames',
              sequence: 1,
              chapter: 'Chapter 1: Motion',
              estimated_read_time: 7,
              has_non_text_content: false,
              page_start: 1,
              page_end: 8,
              current_page: null,
              last_message_at: null,
            },
          ],
        },
      ],
    };
    vi.mocked(getBookModules).mockResolvedValue(mockBook);

    renderBookPage();

    await waitFor(() => {
      // Title appears in both the header h1 and the main h2
      expect(screen.getAllByText('Physics Textbook').length).toBeGreaterThan(0);
    });
    expect(screen.getByText('1.1 Reference Frames')).toBeTruthy();
  });

  it('shows error state when API call fails', async () => {
    const { getBookModules } = await import('../../api/books');
    vi.mocked(getBookModules).mockRejectedValue(new Error('Network error'));

    renderBookPage();

    await waitFor(() => {
      expect(screen.getByText(/failed to load book/i)).toBeTruthy();
    });
  });

  it('shows processing state with spinner and status badge', async () => {
    const { getBookModules } = await import('../../api/books');
    const mockBook: Book = {
      book_id: 'book-1',
      title: 'Processing Book',
      status: 'processing',
      error_message: null,
      ingestion_warnings: [],
      chapters: [],
    };
    vi.mocked(getBookModules).mockResolvedValue(mockBook);

    renderBookPage();

    // The badge renders "Processing..." (the status label)
    await waitFor(() => {
      expect(screen.getByText('Processing...')).toBeTruthy();
    });
    // The spinner with its label should also be present
    expect(screen.getByRole('status')).toBeTruthy();
  });
});
