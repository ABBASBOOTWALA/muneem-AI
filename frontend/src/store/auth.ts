import { create } from "zustand";
import api from "../api/client";

interface AuthState {
  isAuthenticated: boolean;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (data: {
    tenant_name: string;
    email: string;
    password: string;
    full_name: string;
    locale: string;
  }) => Promise<void>;
  logout: () => void;
  checkAuth: () => void;
}

export const useAuth = create<AuthState>((set) => ({
  isAuthenticated: !!localStorage.getItem("access_token"),
  loading: false,

  login: async (email, password) => {
    set({ loading: true });
    try {
      const { data } = await api.post("/auth/login", { email, password });
      localStorage.setItem("access_token", data.access_token);
      localStorage.setItem("refresh_token", data.refresh_token);
      set({ isAuthenticated: true });
    } finally {
      set({ loading: false });
    }
  },

  register: async (body) => {
    set({ loading: true });
    try {
      const { data } = await api.post("/auth/register", body);
      localStorage.setItem("access_token", data.access_token);
      localStorage.setItem("refresh_token", data.refresh_token);
      set({ isAuthenticated: true });
    } finally {
      set({ loading: false });
    }
  },

  logout: () => {
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
    set({ isAuthenticated: false });
  },

  checkAuth: () => {
    set({ isAuthenticated: !!localStorage.getItem("access_token") });
  },
}));
