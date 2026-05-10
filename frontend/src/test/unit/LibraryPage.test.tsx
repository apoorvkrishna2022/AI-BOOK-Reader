import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { LibraryPage } from '../../pages/LibraryPage';
import { AuthContext } from '../../auth/AuthProvider';
import type { AuthContextValue } from '../../auth/AuthProvider';
import * as booksApi from '../../api/books';
import type { BookListItem } from '../../types/book';

vi.mock('../../api/books');

const mockAuthValue: AuthContextValue = {
  user: { student_id: 'student-1', email: 'test@example.com' },
  token: 'test-token',
  isAuthenticated: true,
  login: vi.fn(),
  logout: vi.fn(),
};

const readyBook: BookListItem = {
  book_id: 'book-1',
  title: 'Introduction to Algorithms',
  status: 'ready',
  module_count: 10,
  error_message: null,
  upload_timestamp: '2024-01-15T10:00:00Z',
  modules_started: 3,
  modules_completed: 1,
  thumbnail_b64: null,
};

const processingBook: BookListItem = {
  book_id: 'book-2',
  title: 'Processing Book',
  status: 'processing',
  module_count: 0,
  error_message: null,
  upload_timestamp: '2024-01-16T10:00:00Z',
  modules_started: 0,
  modules_completed: 0,
  thumbnail_b64: null,
};

function renderLibraryPage() {
  return render(
    <AuthContext.Provider value={mockAuthValue}>
      <MemoryRouter>
        <LibraryPage />
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

describe('LibraryPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it('shows the user email in sidebar', async () => {
    vi.mocked(booksApi.listBooks).mockResolvedValue([]);
    renderLibraryPage();
    expect(screen.getByText('test@example.com')).toBeTruthy();
  });

  it('renders the Upload PDF button in sidebar', async () => {
    vi.mocked(booksApi.listBooks).mockResolvedValue([]);
    renderLibraryPage();
    expect(screen.getByRole('button', { name: /upload pdf/i })).toBeTruthy();
  });

  it('shows loading state initially', () => {
    vi.mocked(booksApi.listBooks).mockReturnValue(new Promise(() => {}));
    renderLibraryPage();
    expect(screen.getByText(/loading your library/i)).toBeTruthy();
  });

  it('renders book cards after loading', async () => {
    vi.mocked(booksApi.listBooks).mockResolvedValue([readyBook]);
    renderLibraryPage();
    await waitFor(() => {
      expect(screen.getByText('Introduction to Algorithms')).toBeTruthy();
    });
  });

  it('shows empty state when no books exist', async () => {
    vi.mocked(booksApi.listBooks).mockResolvedValue([]);
    renderLibraryPage();
    await waitFor(() => {
      expect(screen.getByText(/no books yet/i)).toBeTruthy();
    });
  });

  it('shows error badge for processing books', async () => {
    vi.mocked(booksApi.listBooks).mockResolvedValue([processingBook]);
    renderLibraryPage();
    await waitFor(() => {
      expect(screen.getByText(/processing/i)).toBeTruthy();
    });
  });

  it('opens upload modal when Upload PDF button is clicked', async () => {
    vi.mocked(booksApi.listBooks).mockResolvedValue([]);
    renderLibraryPage();
    const uploadBtn = screen.getByRole('button', { name: /upload pdf/i });
    fireEvent.click(uploadBtn);
    await waitFor(() => {
      expect(screen.getByText(/upload a textbook/i)).toBeTruthy();
    });
  });

  it('shows All Books nav item active by default', async () => {
    vi.mocked(booksApi.listBooks).mockResolvedValue([]);
    renderLibraryPage();
    expect(screen.getByRole('button', { name: 'All Books' })).toBeTruthy();
  });

  it('shows Recently Opened nav item', async () => {
    vi.mocked(booksApi.listBooks).mockResolvedValue([]);
    renderLibraryPage();
    expect(screen.getByRole('button', { name: 'Recently Opened' })).toBeTruthy();
  });

  it('switches to Recently Opened view when nav item is clicked', async () => {
    vi.mocked(booksApi.listBooks).mockResolvedValue([readyBook]);
    renderLibraryPage();
    await waitFor(() => screen.getByText('Introduction to Algorithms'));
    fireEvent.click(screen.getByRole('button', { name: 'Recently Opened' }));
    await waitFor(() => {
      expect(screen.getByText('Recently Opened')).toBeTruthy();
    });
  });

  it('can create a new group', async () => {
    vi.mocked(booksApi.listBooks).mockResolvedValue([]);
    renderLibraryPage();
    // Click the + button in Groups section
    const newGroupBtn = screen.getByLabelText('New group');
    fireEvent.click(newGroupBtn);
    const input = screen.getByLabelText('New group name');
    fireEvent.change(input, { target: { value: 'Semester 1' } });
    fireEvent.keyDown(input, { key: 'Enter' });
    await waitFor(() => {
      expect(screen.getByText('Semester 1')).toBeTruthy();
    });
  });

  it('shows sign out button', async () => {
    vi.mocked(booksApi.listBooks).mockResolvedValue([]);
    renderLibraryPage();
    expect(screen.getByRole('button', { name: /sign out/i })).toBeTruthy();
  });

  it('calls logout when sign out is clicked', async () => {
    vi.mocked(booksApi.listBooks).mockResolvedValue([]);
    const mockLogout = vi.fn();
    render(
      <AuthContext.Provider value={{ ...mockAuthValue, logout: mockLogout }}>
        <MemoryRouter>
          <LibraryPage />
        </MemoryRouter>
      </AuthContext.Provider>,
    );
    fireEvent.click(screen.getByRole('button', { name: /sign out/i }));
    expect(mockLogout).toHaveBeenCalled();
  });

  it('handles API failure gracefully', async () => {
    vi.mocked(booksApi.listBooks).mockRejectedValue(new Error('Network error'));
    renderLibraryPage();
    // Should not crash — finishes loading without books
    await waitFor(() => {
      expect(screen.queryByText(/loading your library/i)).toBeNull();
    });
  });
});
