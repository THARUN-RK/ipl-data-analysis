import React, { createContext, useContext, useEffect, useState } from "react";
import { apiFetch, clearTokens, getTokens, setTokens } from "../services/api";
import type { Franchise, User } from "../types";

interface AuthCtx {
  user: User | null;
  franchises: Franchise[];
  activeFranchise: Franchise | null;
  loading: boolean;
  setActiveFranchise: (f: Franchise | null) => void;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshFranchises: () => Promise<void>;
}

const AuthContext = createContext<AuthCtx | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [franchises, setFranchises] = useState<Franchise[]>([]);
  const [activeFranchise, setActiveFranchise] = useState<Franchise | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshFranchises = async () => {
    const list = await apiFetch<Franchise[]>("/franchises");
    setFranchises(list);
    if (list.length && (!activeFranchise || !list.some((f) => f.id === activeFranchise.id))) {
      setActiveFranchise(list[0]);
    }
  };

  useEffect(() => {
    (async () => {
      const { access } = getTokens();
      if (!access) {
        setLoading(false);
        return;
      }
      try {
        const me = await apiFetch<User>("/auth/me");
        setUser(me);
        await refreshFranchises();
      } catch {
        clearTokens();
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const login = async (email: string, password: string) => {
    const tok = await apiFetch<{ access_token: string; refresh_token: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setTokens(tok.access_token, tok.refresh_token);
    const me = await apiFetch<User>("/auth/me");
    setUser(me);
    await refreshFranchises();
  };

  const register = async (email: string, fullName: string, password: string) => {
    await apiFetch<User>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, full_name: fullName, password }),
    });
    await login(email, password);
  };

  const logout = async () => {
    const { refresh } = getTokens();
    if (refresh) {
      await apiFetch("/auth/logout", {
        method: "POST",
        body: JSON.stringify({ refresh_token: refresh }),
      }).catch(() => {});
    }
    clearTokens();
    setUser(null);
    setFranchises([]);
    setActiveFranchise(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, franchises, activeFranchise, loading, setActiveFranchise, login, register, logout, refreshFranchises }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
