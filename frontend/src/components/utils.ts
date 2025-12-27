export function getApiBase() {
  // Use environment variable in production, fallback for development
  return import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
}

export function isProduction() {
  return import.meta.env.VITE_ENVIRONMENT === 'production';
}

export function getAppConfig() {
  return {
    apiBaseUrl: getApiBase(),
    environment: import.meta.env.VITE_ENVIRONMENT || 'development',
    appName: import.meta.env.VITE_APP_NAME || 'AgenticPY Dashboard',
    version: import.meta.env.VITE_APP_VERSION || '1.0.0',
    enableDebugMode: import.meta.env.VITE_ENABLE_DEBUG_MODE === 'true',
    refreshInterval: parseInt(import.meta.env.VITE_DEFAULT_REFRESH_INTERVAL || '5000'),
    maxTaskDisplay: parseInt(import.meta.env.VITE_MAX_TASK_DISPLAY || '50'),
    enableAutoScroll: import.meta.env.VITE_ENABLE_AUTO_SCROLL !== 'false',
  };
}

export async function fetchJSON(
  url: string,
  opts: RequestInit = {},
  timeoutMs = 15000
) {
  const ctrl = new AbortController();
  const id = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const res = await fetch(url, {
      mode: "cors",
      credentials: "include",
      ...opts,
      signal: ctrl.signal,
    });
    if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
    return await res.json();
  } finally {
    clearTimeout(id);
  }
}


