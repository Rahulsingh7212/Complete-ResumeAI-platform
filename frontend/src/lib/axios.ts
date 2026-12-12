import axios from "axios";
import Cookies from "js-cookie";
import type { AuthResponse } from "@/types";

const baseURL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const api = axios.create({ baseURL });

export function saveSession({ access_token, refresh_token }: AuthResponse) {
  const options = { secure: location.protocol === "https:", sameSite: "lax" as const, path: "/" };
  Cookies.set("access_token", access_token, options);
  Cookies.set("refresh_token", refresh_token, options);
}

export function clearSession() {
  Cookies.remove("access_token", { path: "/" });
  Cookies.remove("refresh_token", { path: "/" });
}

async function refreshSession(failedAuthorization: string) {
  const access = Cookies.get("access_token");
  if (access && failedAuthorization !== `Bearer ${access}`) return;

  const refresh = Cookies.get("refresh_token");
  if (!refresh) {
    clearSession();
    location.assign("/login");
    throw new Error("Please sign in again.");
  }
  try {
    const { data } = await axios.post<AuthResponse>(`${baseURL}/auth/refresh`, { refresh_token: refresh });
    if (Cookies.get("refresh_token") === refresh) saveSession(data);
  } catch (error) {
    if (Cookies.get("refresh_token") !== refresh && Cookies.get("access_token")) return;
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      clearSession();
      location.assign("/login");
    }
    throw error;
  }
}

let pendingRefresh: Promise<void> | undefined;
api.interceptors.request.use((config) => {
  const token = Cookies.get("access_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  else delete config.headers.Authorization;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const request = error.config;
    if (error.response?.status !== 401 || !request || request._retry ||
        ["/auth/login", "/auth/register"].includes(request.url)) throw error;

    request._retry = true;
    if (!pendingRefresh) {
      const refresh = () => refreshSession(String(request.headers.Authorization || ""));
      const work = navigator.locks ? navigator.locks.request("resumeai-session-refresh", refresh) : refresh();
      pendingRefresh = Promise.resolve(work).finally(() => { pendingRefresh = undefined; });
    }
    await pendingRefresh;
    return api(request);
  },
);

export default api;
