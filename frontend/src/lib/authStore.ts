import { create } from "zustand";
import type { UserSummary } from "./types";

interface AuthState {
  accessToken: string | null;
  user: UserSummary | null;
  bootstrapped: boolean;
  setSession: (accessToken: string, user?: UserSummary | null) => void;
  setUser: (user: UserSummary | null) => void;
  setBootstrapped: (val: boolean) => void;
  clearSession: () => void;
}

/**
 * Security invariant: JWT accessToken is kept strictly in JS memory.
 * Refresh token resides solely in the backend-issued httpOnly `df_refresh` cookie.
 */
export const useAuthStore = create<AuthState>((set) => ({
  accessToken: null,
  user: null,
  bootstrapped: false,
  setSession: (accessToken, user) =>
    set((state) => ({
      accessToken,
      user: user !== undefined ? user : state.user,
      bootstrapped: true,
    })),
  setUser: (user) => set({ user }),
  setBootstrapped: (val) => set({ bootstrapped: val }),
  clearSession: () => set({ accessToken: null, user: null, bootstrapped: true }),
}));
