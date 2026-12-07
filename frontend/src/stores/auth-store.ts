import { create } from "zustand";
import type { AuthSession, User } from "@/types";

const AUTH_STORAGE_KEY = "genesis_auth_session";

interface AuthState {
  session: AuthSession | null;
  isHydrated: boolean;
  setSession: (session: AuthSession) => void;
  updateUser: (user: User) => void;
  clearSession: () => void;
  hydrate: () => void;
}

function isSessionExpired(session: AuthSession): boolean {
  const expiresAt = new Date(session.expiresAt).getTime();
  return Number.isNaN(expiresAt) || expiresAt <= Date.now();
}

export const useAuthStore = create<AuthState>((set) => ({
  session: null,
  isHydrated: false,

  setSession: (session) => {
    if (typeof window !== "undefined") {
      window.localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session));
    }
    set({ session, isHydrated: true });
  },

  updateUser: (user) => {
    set((state) => {
      if (!state.session) return state;
      const updated: AuthSession = { ...state.session, user };
      if (typeof window !== "undefined") {
        window.localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(updated));
      }
      return { session: updated };
    });
  },

  clearSession: () => {
    if (typeof window !== "undefined") {
      window.localStorage.removeItem(AUTH_STORAGE_KEY);
    }
    set({ session: null, isHydrated: true });
  },

  hydrate: () => {
    if (typeof window === "undefined") {
      set({ isHydrated: true });
      return;
    }
    try {
      const raw = window.localStorage.getItem(AUTH_STORAGE_KEY);
      if (!raw) {
        set({ session: null, isHydrated: true });
        return;
      }
      const parsed = JSON.parse(raw) as AuthSession;
      if (isSessionExpired(parsed)) {
        window.localStorage.removeItem(AUTH_STORAGE_KEY);
        set({ session: null, isHydrated: true });
        return;
      }
      set({ session: parsed, isHydrated: true });
    } catch {
      window.localStorage.removeItem(AUTH_STORAGE_KEY);
      set({ session: null, isHydrated: true });
    }
  },
}));
