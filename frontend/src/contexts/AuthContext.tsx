import { createContext, useContext, useState, useEffect, useCallback, type ReactNode } from 'react';
import * as authApi from '../api/auth';
import type { User, LoginRequest, RegisterRequest } from '../types';

interface AuthContextType {
  user: User | null;
  loading: boolean;
  login: (data: LoginRequest) => Promise<void>;
  register: (data: RegisterRequest) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const stored = localStorage.getItem('lexai_user');
    if (stored) {
      try {
        setUser(JSON.parse(stored));
      } catch { /* ignore */ }
    }
    authApi.getCurrentUser().then((u) => {
      if (u) {
        setUser(u);
        localStorage.setItem('lexai_user', JSON.stringify(u));
      } else {
        setUser(null);
        localStorage.removeItem('lexai_user');
      }
    }).catch(() => {
      // On network error, keep cached user data if available —
      // the role may be stale but at least the user stays logged in.
      // They can refresh or re-login to get fresh data.
    }).finally(() => setLoading(false));
  }, []);

  const login = useCallback(async (data: LoginRequest) => {
    const result = await authApi.login(data);
    const userObj: User = {
      id: result.user_id,
      email: result.email,
      role: result.role,
      full_name: null,
      is_active: true,
    };
    setUser(userObj);
    localStorage.setItem('lexai_user', JSON.stringify(userObj));
  }, []);

  const register = useCallback(async (data: RegisterRequest) => {
    const created = await authApi.register(data);
    setUser(created);
    localStorage.setItem('lexai_user', JSON.stringify(created));
  }, []);

  const logout = useCallback(async () => {
    await authApi.logout();
    setUser(null);
    localStorage.removeItem('lexai_user');
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
