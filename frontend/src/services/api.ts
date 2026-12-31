import axios from "axios";

const TOKEN_KEY = "nexus-token";

// sessionStorage: survives a reload, and is gone when the tab is closed.
export const tokenStore = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (token: string) => sessionStorage.setItem(TOKEN_KEY, token),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
};

export const api = axios.create({ baseURL: "/api/v1" });

api.interceptors.request.use((config) => {
  const token = tokenStore.get();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let onSessionExpired = () => {};

/** Called when the backend no longer accepts the token. */
export function setSessionExpiredHandler(handler: () => void) {
  onSessionExpired = handler;
}

api.interceptors.response.use(undefined, (error: unknown) => {
  if (axios.isAxiosError(error) && error.response?.status === 401) {
    // An answer to an old token must not log out a user who just logged in
    // again. A wrong password is also a 401, but was sent without a token.
    const sent = error.config?.headers.Authorization;
    if (sent && sent === `Bearer ${tokenStore.get()}`) onSessionExpired();
  }
  return Promise.reject(error);
});

/** A message for the user. FastAPI puts it into "detail". */
export function errorMessage(error: unknown): string {
  if (!axios.isAxiosError(error)) return "Something went wrong. Try again.";
  const detail: unknown = error.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    // Rejected input: one entry for each field.
    return detail
      .map((item) => `${String(item.loc?.at(-1) ?? "input")}: ${item.msg}`)
      .join(". ");
  }
  if (!error.response || error.response.status >= 500) {
    return "The server did not answer. Check that the backend is running.";
  }
  return "Something went wrong. Try again.";
}
