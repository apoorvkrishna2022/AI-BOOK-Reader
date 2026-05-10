// Auth state provider. Provides { user, token, login, logout, isAuthenticated }.
// JWT is persisted in localStorage. On mount, validates token presence (not expiry — backend handles that).

import { createContext, useState, useCallback, useEffect } from 'react';
import type { ReactNode } from 'react';

export interface User {
  student_id: string;
  email: string;
}

export interface AuthContextValue {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  login: (token: string, user: User) => void;
  logout: () => void;
}

// Exported so useAuth.ts can consume it with a non-null assertion
export const AuthContext = createContext<AuthContextValue | null>(null);

const TOKEN_KEY = 'auth_token';
const USER_KEY = 'auth_user';

function loadPersistedAuth(): { token: string | null; user: User | null } {
  const token = localStorage.getItem(TOKEN_KEY);
  const raw = localStorage.getItem(USER_KEY);
  if (!token || !raw) return { token: null, user: null };
  try {
    const user = JSON.parse(raw) as User;
    return { token, user };
  } catch {
    return { token: null, user: null };
  }
}

interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [token, setToken] = useState<string | null>(() => loadPersistedAuth().token);
  const [user, setUser] = useState<User | null>(() => loadPersistedAuth().user);

  // Sync any external localStorage clear (e.g., from apiClient interceptor on 401)
  useEffect(() => {
    function handleStorageChange(e: StorageEvent) {
      if (e.key === TOKEN_KEY && e.newValue === null) {
        setToken(null);
        setUser(null);
      }
    }
    window.addEventListener('storage', handleStorageChange);
    return () => window.removeEventListener('storage', handleStorageChange);
  }, []);

  const login = useCallback((newToken: string, newUser: User) => {
    localStorage.setItem(TOKEN_KEY, newToken);
    localStorage.setItem(USER_KEY, JSON.stringify(newUser));
    setToken(newToken);
    setUser(newUser);
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    setToken(null);
    setUser(null);
  }, []);

  const value: AuthContextValue = {
    user,
    token,
    isAuthenticated: token !== null,
    login,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
