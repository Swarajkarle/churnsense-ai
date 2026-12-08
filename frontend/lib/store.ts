/**
 * ChurnSense AI — Client Authentication Store (REBUILT)
 *
 * Reconstructed from frontend component contracts (login, register, profile,
 * dashboard layout, and sidebar) because the original frontend/lib/ was excluded
 * by `.gitignore` (`lib/`).
 */

import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { User } from "@/types";

interface AuthState {
  user: User | null;
  token: string | null;
  setAuth: (user: User, token: string) => void;
  clearAuth: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      user: null,
      token: null,
      setAuth: (user: User, token: string) => {
        if (typeof window !== "undefined") {
          localStorage.setItem("access_token", token);
        }
        set({ user, token });
      },
      clearAuth: () => {
        if (typeof window !== "undefined") {
          localStorage.removeItem("access_token");
        }
        set({ user: null, token: null });
      },
    }),
    {
      name: "churnsense-auth",
    }
  )
);
