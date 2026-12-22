const API_BASE = (import.meta.env.VITE_API_URL || "/api").replace(/\/+$/, "");

export function apiUrl(path) {
  return `${API_BASE}/${path.replace(/^\/+/, "")}`;
}

export function websocketUrl(path) {
  const url = new URL(API_BASE, window.location.origin);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.pathname = `${url.pathname.replace(/\/+$/, "")}/${path.replace(/^\/+/, "")}`;
  return url.toString();
}
