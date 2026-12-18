import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { authStore } from './api/auth-store';
import { api, unwrap, type Schemas } from './api/client';
import { useToast } from './components/Toast';

type User = Schemas['UserDto'];
interface AuthApi {
  user: User | null;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const Ctx = createContext<AuthApi | null>(null);

export function useAuth(): AuthApi {
  const c = useContext(Ctx);
  if (!c) throw new Error('useAuth outside AuthProvider');
  return c;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const toast = useToast();

  const logout = useCallback(() => {
    authStore.set(null);
    setUser(null);
  }, []);

  useEffect(() => {
    authStore.onUnauthorized(() => {
      if (authStore.get()) toast.push('info', 'Session expired. Please sign in again.');
      logout();
    });
    return () => authStore.onUnauthorized(null);
  }, [logout, toast]);

  const login = useCallback(async (email: string, password: string) => {
    const res = unwrap(await api.POST('/api/auth/login', { body: { email, password } }));
    authStore.set(res.token ?? null);
    setUser(res.user ?? null);
  }, []);

  const value = useMemo(() => ({ user, login, logout }), [user, login, logout]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function RequireAuth({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const loc = useLocation();
  return user ? <>{children}</> : <Navigate to="/login" replace state={{ from: loc.pathname }} />;
}

export function RequireAdmin({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  return user?.role === 'ADMIN' ? <>{children}</> : <Navigate to="/" replace />;
}
