// Tests for ModulePage — including the critical US-08 requirement:
// notes generation must fire on unmount.

import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, act } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ModulePage } from '../../pages/ModulePage';
import { AuthContext } from '../../auth/AuthProvider';
import type { AuthContextValue } from '../../auth/AuthProvider';
import { ToastProvider } from '../../components/common/Toast';
import type { Module } from '../../types/module';

vi.mock('../../api/modules', () => ({
  getModule: vi.fn(),
  postMessage: vi.fn(),
}));

vi.mock('../../api/notes', () => ({
  getNotes: vi.fn().mockResolvedValue(null),
  generateNotes: vi.fn().mockResolvedValue({ status: 'in_progress' }),
  putNotes: vi.fn(),
}));

const mockAuthValue: AuthContextValue = {
  user: { student_id: 'student-1', email: 'test@example.com' },
  token: 'test-token',
  isAuthenticated: true,
  login: vi.fn(),
  logout: vi.fn(),
};

const mockModule: Module = {
  module_id: 'mod-1',
  book_id: 'book-1',
  student_id: 'student-1',
  title: '1.1 Reference Frames',
  sequence: 1,
  chapter: 'Chapter 1: Motion',
  chapter_index: 1,
  page_start: 1,
  page_end: 5,
  current_page: null,
  source_text: 'Reference frames are coordinate systems used to describe motion.',
  summary: 'This module introduces reference frames.',
  prerequisites: [],
  key_concepts: ['reference frame', 'inertial frame'],
  estimated_read_time: 7,
  has_non_text_content: false,
  ingestion_warnings: [],
  conversation_history: [],
  notes: null,
  notes_generation_status: 'idle',
  notes_generation_started_at: null,
  last_message_at: null,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

function renderModulePage(moduleId = 'mod-1') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <AuthContext.Provider value={mockAuthValue}>
        <ToastProvider>
          <MemoryRouter initialEntries={[`/modules/${moduleId}`]}>
            <Routes>
              <Route path="/modules/:moduleId" element={<ModulePage />} />
            </Routes>
          </MemoryRouter>
        </ToastProvider>
      </AuthContext.Provider>
    </QueryClientProvider>,
  );
}

describe('ModulePage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('shows loading spinner while fetching module', async () => {
    const { getModule } = await import('../../api/modules');
    vi.mocked(getModule).mockReturnValue(new Promise(() => {}));

    renderModulePage();
    expect(screen.getByRole('status')).toBeTruthy();
  });

  it('renders module content on successful fetch', async () => {
    const { getModule } = await import('../../api/modules');
    vi.mocked(getModule).mockResolvedValue(mockModule);

    renderModulePage();

    await waitFor(() => {
      // Module title appears in both the breadcrumb and the h1 — use heading role to be specific
      expect(screen.getByRole('heading', { name: '1.1 Reference Frames' })).toBeTruthy();
    });
    expect(screen.getByText('This module introduces reference frames.')).toBeTruthy();
  });

  it('renders key concepts as tags', async () => {
    const { getModule } = await import('../../api/modules');
    vi.mocked(getModule).mockResolvedValue(mockModule);

    renderModulePage();

    await waitFor(() => {
      expect(screen.getByText('reference frame')).toBeTruthy();
      expect(screen.getByText('inertial frame')).toBeTruthy();
    });
  });

  it('shows error state when module fetch fails', async () => {
    const { getModule } = await import('../../api/modules');
    vi.mocked(getModule).mockRejectedValue(new Error('Module not found'));

    renderModulePage();

    await waitFor(() => {
      expect(screen.getByText(/failed to load module/i)).toBeTruthy();
    });
  });

  it('shows NonTextBanner when has_non_text_content is true', async () => {
    const { getModule } = await import('../../api/modules');
    vi.mocked(getModule).mockResolvedValue({
      ...mockModule,
      has_non_text_content: true,
    });

    renderModulePage();

    await waitFor(() => {
      expect(
        screen.getByText(
          'This module contains figures, tables, or equations that are not shown in the text view.',
        ),
      ).toBeTruthy();
    });
  });

  // CRITICAL: US-08 — notes generation fires on unmount
  it('fires generateNotes on component unmount', async () => {
    const { getModule } = await import('../../api/modules');
    const { generateNotes } = await import('../../api/notes');
    vi.mocked(getModule).mockResolvedValue(mockModule);

    const { unmount } = renderModulePage();

    await waitFor(() => {
      // Use heading role to avoid ambiguity with the breadcrumb span
      expect(screen.getByRole('heading', { name: '1.1 Reference Frames' })).toBeTruthy();
    });

    act(() => {
      unmount();
    });

    // generateNotes should have been called with the moduleId on unmount
    expect(vi.mocked(generateNotes)).toHaveBeenCalledWith('mod-1');
  });
});
