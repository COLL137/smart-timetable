const configuredApiUrl = import.meta.env.VITE_API_URL?.trim();

export const API = (
  configuredApiUrl || "http://127.0.0.1:5000/api"
).replace(/\/+$/, "");

export function getAuthToken() {
  return localStorage.getItem("smart-timetable-auth-token");
}

export function authFetch(url, options = {}) {
  const token = getAuthToken();
  const headers = new Headers(options.headers || {});

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  return fetch(url, {
    ...options,
    headers,
  });
}
