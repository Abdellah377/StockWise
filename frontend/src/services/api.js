/**
 * HTTP client for the StockWise FastAPI backend.
 * Failed requests stay failed. They are never replaced with demonstration data.
 */

const configuredBaseUrl = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/$/, "");
if (import.meta.env.PROD && !configuredBaseUrl) {
  throw new Error("VITE_API_BASE_URL is required for production builds.");
}
const DEFAULT_BASE_URL = configuredBaseUrl || "http://localhost:8000";
const STORAGE_KEY_BASE_URL = "stockwise_api_url";

function formatDetail(detail) {
  if (detail == null) return "";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && typeof item === "object") {
          const location = Array.isArray(item.loc) ? item.loc.filter((part) => part !== "body").join(".") : "";
          return location ? `${location}: ${item.msg || JSON.stringify(item)}` : item.msg || JSON.stringify(item);
        }
        return String(item);
      })
      .join(" ");
  }
  if (typeof detail === "object") {
    if (typeof detail.message === "string") return detail.message;
    return JSON.stringify(detail);
  }
  return String(detail);
}

class ApiClient {
  constructor() {
    const savedDevelopmentUrl = typeof localStorage === "undefined" ? null : localStorage.getItem(STORAGE_KEY_BASE_URL);
    this.baseUrl = import.meta.env.PROD
      ? DEFAULT_BASE_URL
      : savedDevelopmentUrl || DEFAULT_BASE_URL;
    this.accessToken = null;
    this.listeners = new Set();
    this.unauthorizedListeners = new Set();
  }

  getBaseUrl() {
    return this.baseUrl;
  }

  setBaseUrl(url) {
    if (import.meta.env.PROD) {
      throw new Error("The API URL is fixed by the production build configuration.");
    }
    this.baseUrl = url.replace(/\/$/, "");
    if (typeof localStorage !== "undefined") localStorage.setItem(STORAGE_KEY_BASE_URL, this.baseUrl);
    this.notifyListeners();
  }

  canChangeBaseUrl() {
    return !import.meta.env.PROD;
  }

  setAccessToken(token) {
    this.accessToken = token || null;
  }

  clearAccessToken() {
    this.accessToken = null;
  }

  subscribeUnauthorized(listener) {
    this.unauthorizedListeners.add(listener);
    return () => this.unauthorizedListeners.delete(listener);
  }

  notifyUnauthorized() {
    this.clearAccessToken();
    for (const listener of this.unauthorizedListeners) listener();
  }

  subscribe(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  notifyListeners() {
    for (const listener of this.listeners) {
      listener({ baseUrl: this.baseUrl });
    }
  }

  async checkHealth() {
    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 2500);
      const response = await fetch(`${this.baseUrl}/health`, {
        method: "GET",
        signal: controller.signal,
        headers: { Accept: "application/json" },
      });
      clearTimeout(timeoutId);
      return { online: response.ok, status: response.status, url: this.baseUrl };
    } catch (error) {
      return {
        online: false,
        error: error.name === "AbortError" ? "Connection timeout" : "Backend unreachable",
        url: this.baseUrl,
      };
    }
  }

  async request(endpoint, options = {}) {
    const url = `${this.baseUrl}${endpoint.startsWith("/") ? endpoint : `/${endpoint}`}`;
    const timeoutMs = options.timeout || 20000;
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
    const externalSignal = options.signal;
    let signal = controller.signal;
    if (externalSignal) {
      if (typeof AbortSignal.any === "function") {
        signal = AbortSignal.any([controller.signal, externalSignal]);
      } else if (externalSignal.aborted) {
        controller.abort();
      } else {
        externalSignal.addEventListener("abort", () => controller.abort(), { once: true });
      }
    }
    try {
      const authorization = options.auth !== false && this.accessToken
        ? { Authorization: `Bearer ${this.accessToken}` }
        : {};
      const response = await fetch(url, {
        method: options.method || "GET",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
          ...authorization,
          ...(options.headers || {}),
        },
        body: options.body,
        signal,
      });
      clearTimeout(timeoutId);
      if (!response.ok) {
        if (response.status === 401 && options.auth !== false) this.notifyUnauthorized();
        let message = `HTTP ${response.status}`;
        try {
          const errorData = await response.json();
          message = formatDetail(errorData.detail) || errorData.message || message;
        } catch {
          // The body was not JSON.
        }
        const error = new Error(message);
        error.status = response.status;
        throw error;
      }
      if (response.status === 204) return null;
      return await response.json();
    } catch (error) {
      clearTimeout(timeoutId);
      if (error.name === "AbortError") {
        if (externalSignal?.aborted) throw new Error("Request cancelled.");
        throw new Error(`The request timed out after ${Math.round(timeoutMs / 1000)} seconds.`);
      }
      throw error;
    }
  }

  get(endpoint, options = {}) {
    return this.request(endpoint, { ...options, method: "GET" });
  }

  post(endpoint, body, options = {}) {
    return this.request(endpoint, { ...options, method: "POST", body: JSON.stringify(body) });
  }

  put(endpoint, body, options = {}) {
    return this.request(endpoint, { ...options, method: "PUT", body: JSON.stringify(body) });
  }

  delete(endpoint, options = {}) {
    return this.request(endpoint, { ...options, method: "DELETE" });
  }
}

export const api = new ApiClient();
export default api;
