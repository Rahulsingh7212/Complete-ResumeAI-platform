import api, { clearSession, saveSession } from "@/lib/axios";
import { signOut } from "next-auth/react";
import type { AuthResponse, LoginPayload, RegisterPayload } from "@/types";

export async function registerUser(payload: RegisterPayload): Promise<AuthResponse> {
  const { data } = await api.post<AuthResponse>("/auth/register", payload);
  saveSession(data);
  return data;
}

export async function loginUser(payload: LoginPayload): Promise<AuthResponse> {
  const { data } = await api.post<AuthResponse>("/auth/login", payload);
  saveSession(data);
  return data;
}

export async function logoutUser(): Promise<void> {
  try {
    await api.post("/auth/logout");
  } finally {
    clearSession();
    try {
      await signOut({ redirect: false });
    } finally {
      location.assign("/login");
    }
  }
}

export async function getMe() {
  const response = await api.get("/auth/me");
  return response.data;
}
