import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { LoginPage } from '../../pages/LoginPage';
import { AuthContext } from '../../auth/AuthProvider';
import type { AuthContextValue } from '../../auth/AuthProvider';

// Mock apiClient to avoid real HTTP calls
vi.mock('../../api/client', () => ({
  default: {
    post: vi.fn(),
    interceptors: {
      request: { use: vi.fn() },
      response: { use: vi.fn() },
    },
  },
}));

const mockLogin = vi.fn();
const mockAuthValue: AuthContextValue = {
  user: null,
  token: null,
  isAuthenticated: false,
  login: mockLogin,
  logout: vi.fn(),
};

function renderLoginPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <AuthContext.Provider value={mockAuthValue}>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </AuthContext.Provider>
    </QueryClientProvider>,
  );
}

describe('LoginPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders happy path — email and password fields, sign in button', () => {
    renderLoginPage();
    expect(screen.getByLabelText(/email/i)).toBeTruthy();
    expect(screen.getByLabelText(/password/i)).toBeTruthy();
    expect(screen.getByRole('button', { name: /sign in/i })).toBeTruthy();
  });

  it('shows loading state while submitting', async () => {
    const { default: apiClient } = await import('../../api/client');
    // Make the post never resolve during the test
    vi.mocked(apiClient.post).mockReturnValue(new Promise(() => {}));

    renderLoginPage();
    const user = userEvent.setup();

    await user.type(screen.getByLabelText(/email/i), 'user@test.com');
    await user.type(screen.getByLabelText(/password/i), 'password123');
    await user.click(screen.getByRole('button', { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /signing in/i })).toBeTruthy();
    });
  });

  it('shows error message on API failure', async () => {
    const { default: apiClient } = await import('../../api/client');
    vi.mocked(apiClient.post).mockRejectedValueOnce({
      code: 'INVALID_CREDENTIALS',
      message: 'Invalid credentials.',
      details: null,
    });

    renderLoginPage();
    const user = userEvent.setup();

    await user.type(screen.getByLabelText(/email/i), 'bad@test.com');
    await user.type(screen.getByLabelText(/password/i), 'wrongpass');
    await user.click(screen.getByRole('button', { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeTruthy();
    });
  });
});
