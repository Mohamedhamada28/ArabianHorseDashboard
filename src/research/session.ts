export type ApiUser = {
  id: string;
  email: string;
  display_name: string;
  roles: string[];
  permissions: string[];
};
export type TokenPair = {
  access_token: string;
  refresh_token: string;
  expires_in: number;
  user: ApiUser;
};
const API = "/api/v1";
const ACCESS_KEY = "arabianhorse.access";
const REFRESH_KEY = "arabianhorse.refresh";
let refreshPromise: Promise<boolean> | null = null;
const token = (key: string) => sessionStorage.getItem(key);
const save = (pair: TokenPair) => {
  sessionStorage.setItem(ACCESS_KEY, pair.access_token);
  sessionStorage.setItem(REFRESH_KEY, pair.refresh_token);
};
export const clearSession = () => {
  sessionStorage.removeItem(ACCESS_KEY);
  sessionStorage.removeItem(REFRESH_KEY);
};

async function decode<T>(response: Response): Promise<T> {
  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();
  if (!response.ok) {
    const message =
      typeof data === "object" && data
        ? ((data as any).detail ?? (data as any).error)
        : data;
    throw new Error(
      typeof message === "string"
        ? message
        : `Request failed (${response.status})`,
    );
  }
  return data as T;
}
async function refresh(): Promise<boolean> {
  if (refreshPromise) return refreshPromise;
  const refreshToken = token(REFRESH_KEY);
  if (!refreshToken) return false;
  refreshPromise = (async () => {
    try {
      const response = await fetch(`${API}/auth/refresh`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      const pair = await decode<TokenPair>(response);
      save(pair);
      return true;
    } catch {
      clearSession();
      return false;
    } finally {
      refreshPromise = null;
    }
  })();
  return refreshPromise;
}
const guestKey = "arabianhorse.guest";
export const isGuest = () => sessionStorage.getItem(guestKey) === "1";
export function enterGuest() {
  clearSession();
  sessionStorage.setItem(guestKey, "1");
}
export const leaveGuest = () => sessionStorage.removeItem(guestKey);
export const guestUser: ApiUser = {
  id: "guest",
  email: "",
  display_name: "زائر · Guest",
  roles: ["guest"],
  permissions: [],
};

export async function request<T>(
  path: string,
  init: RequestInit = {},
  retry = true,
): Promise<T> {
  const headers = new Headers(init.headers);
  if (!(init.body instanceof FormData) && !headers.has("content-type"))
    headers.set("content-type", "application/json");
  const adminRequest = path.startsWith("/research/admin/");
  if (adminRequest && isGuest() && !token(ACCESS_KEY))
    throw new Error("Administrator sign-in required.");
  if (!adminRequest && isGuest() && path.startsWith("/research/")) {
    return decode<T>(await fetch(API + "/guest" + path, { ...init, headers }));
  }
  const access = token(ACCESS_KEY);
  if (access) headers.set("authorization", `Bearer ${access}`);
  let response = await fetch(`${API}${path}`, { ...init, headers });
  if (
    response.status === 401 &&
    retry &&
    !["/auth/login", "/auth/refresh", "/auth/register"].includes(path)
  ) {
    if (await refresh()) return request<T>(path, init, false);
    clearSession();
    window.dispatchEvent(new Event("arabianhorse:unauthorized"));
  }
  return decode<T>(response);
}
export const backendApi = {
  login: async (email: string, password: string) => {
    const pair = await decode<TokenPair>(
      await fetch(`${API}/auth/login`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ email, password }),
      }),
    );
    leaveGuest();
    save(pair);
    return pair.user;
  },
  me: () => request<ApiUser>("/auth/me"),
  logout: async () => {
    try {
      await request("/auth/logout", { method: "POST" });
    } finally {
      clearSession();
    }
  },
};
