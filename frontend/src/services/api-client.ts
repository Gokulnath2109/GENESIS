import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";
import { env } from "@/config/env";
import { useAuthStore } from "@/stores/auth-store";
import type { ApiError } from "@/types";

export const apiClient = axios.create({
  baseURL: env.apiBaseUrl,
  timeout: 20000,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const session = useAuthStore.getState().session;
  if (session?.accessToken) {
    config.headers.Authorization = `Bearer ${session.accessToken}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<{ detail?: string; code?: string; message?: string }>) => {
    const status = error.response?.status ?? 0;

    if (status === 401) {
      useAuthStore.getState().clearSession();
    }

    const normalized: ApiError = {
      status,
      code:
        error.response?.data?.code ??
        (status === 0 ? "NETWORK_ERROR" : `HTTP_${status}`),
      message:
        error.response?.data?.detail ??
        error.response?.data?.message ??
        error.message ??
        "An unexpected API error occurred.",
    };

    return Promise.reject(normalized);
  }
);
