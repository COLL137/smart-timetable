const configuredApiUrl = import.meta.env.VITE_API_URL?.trim();

export const API = (
  configuredApiUrl || "http://127.0.0.1:5000/api"
).replace(/\/+$/, "");
