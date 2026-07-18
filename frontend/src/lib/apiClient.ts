import axios, { AxiosError, AxiosInstance } from "axios";
import { supabase } from "./supabaseClient";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api";

export const apiClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  // District Health scores against 4 separately-trained ML models in one
  // request; the very first call after the model cache expires (every 6h)
  // has to actually fit them, which can take longer than the default
  // 20s on a full multi-year dataset. Subsequent calls hit the on-disk
  // cache and return quickly.
  timeout: 60000,
  headers: { "Content-Type": "application/json" },
});

// Attach the current Supabase session's access token to every request.
apiClient.interceptors.request.use(async (config) => {
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  if (token) {
    config.headers = config.headers ?? {};
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export interface ApiErrorShape {
  success: false;
  detail: string;
  errors?: unknown;
  error_id?: string;
}

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<ApiErrorShape>) => {
    const detail = error.response?.data?.detail ?? error.message ?? "Unknown API error";
    // Re-throw a normalized error so hooks/components don't need to know
    // about Axios internals.
    return Promise.reject(new Error(detail));
  }
);

export default apiClient;
