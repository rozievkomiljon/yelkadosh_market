import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { AuthResponse, User } from '../types';
import { api, clearTokens, getAccessToken, getRefreshToken, setTokens } from './api';

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  isStaff: boolean;
  isOwner: boolean;
  authModalOpen: boolean;
  openAuthModal: () => void;
  closeAuthModal: () => void;
  login: (phone: string, password: string) => Promise<User>;
  register: (phone: string, password: string, fullName: string) => Promise<User>;
  verifyOtp: (phone: string, code: string, fullName?: string) => Promise<User>;
  logout: () => Promise<void>;
  refreshMe: () => Promise<User | null>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function saveAuthResponse(res: AuthResponse): User {
  const access = res.tokens?.access ?? res.access;
  const refresh = res.tokens?.refresh ?? res.refresh;
  if (access) {
    setTokens(access, refresh);
  }
  return res.user;
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(() => Boolean(getAccessToken()));
  const [authModalOpen, setAuthModalOpen] = useState<boolean>(false);

  const refreshMe = useCallback(async (): Promise<User | null> => {
    if (!getAccessToken()) {
      setUser(null);
      setIsLoading(false);
      return null;
    }
    try {
      const me = await api.getMe();
      setUser(me);
      return me;
    } catch {
      clearTokens();
      setUser(null);
      return null;
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshMe();
  }, [refreshMe]);

  const login = useCallback(async (phone: string, password: string): Promise<User> => {
    const res = await api.login(phone, password);
    const saved = saveAuthResponse(res);
    setUser(saved);
    return saved;
  }, []);

  const register = useCallback(async (phone: string, password: string, fullName: string): Promise<User> => {
    const res = await api.register(phone, password, fullName);
    const saved = saveAuthResponse(res);
    setUser(saved);
    return saved;
  }, []);

  const verifyOtp = useCallback(async (phone: string, code: string, fullName?: string): Promise<User> => {
    const res = await api.verifyOtp(phone, code, fullName);
    const saved = saveAuthResponse(res);
    setUser(saved);
    return saved;
  }, []);

  const logout = useCallback(async (): Promise<void> => {
    const refresh = getRefreshToken();
    try {
      if (refresh) {
        await api.logout(refresh);
      }
    } catch {
      // Clear local session regardless of server logout response
    } finally {
      clearTokens();
      setUser(null);
    }
  }, []);

  const openAuthModal = useCallback(() => setAuthModalOpen(true), []);
  const closeAuthModal = useCallback(() => setAuthModalOpen(false), []);

  const isStaff = user?.role === 'staff' || user?.role === 'owner';
  const isOwner = user?.role === 'owner';

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isLoading,
      isAuthenticated: Boolean(user),
      isStaff,
      isOwner,
      authModalOpen,
      openAuthModal,
      closeAuthModal,
      login,
      register,
      verifyOtp,
      logout,
      refreshMe,
    }),
    [
      user,
      isLoading,
      isStaff,
      isOwner,
      authModalOpen,
      openAuthModal,
      closeAuthModal,
      login,
      register,
      verifyOtp,
      logout,
      refreshMe,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return ctx;
}
