import { env } from "@/config/env";
import { apiClient } from "./api-client";
import { mockAdapter } from "./mock/mock-adapter";
import type {
  AuthSession,
  ForgotPasswordRequest,
  LoginRequest,
  RegisterRequest,
  ResetPasswordRequest,
} from "@/types";

export const authService = {
  async login(payload: LoginRequest): Promise<AuthSession> {
    if (env.enableMockMode) {
      return mockAdapter.login(payload);
    }
    const { data } = await apiClient.post<AuthSession>("/auth/login", payload);
    return data;
  },

  async register(payload: RegisterRequest): Promise<AuthSession> {
    if (env.enableMockMode) {
      return mockAdapter.register(payload);
    }
    const { data } = await apiClient.post<AuthSession>("/auth/register", payload);
    return data;
  },

  async forgotPassword(payload: ForgotPasswordRequest): Promise<{ message: string }> {
    if (env.enableMockMode) {
      return mockAdapter.forgotPassword();
    }
    const { data } = await apiClient.post<{ message: string }>(
      "/auth/forgot-password",
      payload
    );
    return data;
  },

  async resetPassword(payload: ResetPasswordRequest): Promise<{ message: string }> {
    if (env.enableMockMode) {
      return mockAdapter.resetPassword();
    }
    const { data } = await apiClient.post<{ message: string }>(
      "/auth/reset-password",
      payload
    );
    return data;
  },

  async logout(): Promise<void> {
    if (env.enableMockMode) {
      return;
    }
    await apiClient.post("/auth/logout");
  },
};
