import { env } from "@/config/env";
import { apiClient } from "./api-client";
import { mockAdapter } from "./mock/mock-adapter";
import type { ApiHealthStatus, User } from "@/types";

export const userService = {
  async getProfile(): Promise<User> {
    if (env.enableMockMode) {
      return mockAdapter.getProfile();
    }
    const { data } = await apiClient.get<User>("/users/me");
    return data;
  },

  async updateProfile(
    patch: Partial<Pick<User, "fullName" | "institution">>
  ): Promise<User> {
    if (env.enableMockMode) {
      return mockAdapter.updateProfile(patch);
    }
    const { data } = await apiClient.patch<User>("/users/me", patch);
    return data;
  },

  async checkApiHealth(): Promise<ApiHealthStatus> {
    if (env.enableMockMode) {
      return mockAdapter.getApiHealth(env.apiBaseUrl);
    }
    const started = performance.now();
    try {
      await apiClient.get("/health");
      return {
        connected: true,
        mode: "live",
        apiBaseUrl: env.apiBaseUrl,
        latencyMs: Math.round(performance.now() - started),
        checkedAt: new Date().toISOString(),
        message: "Connected to GENESIS FastAPI backend.",
      };
    } catch {
      return {
        connected: false,
        mode: "live",
        apiBaseUrl: env.apiBaseUrl,
        checkedAt: new Date().toISOString(),
        message: "Unable to reach GENESIS FastAPI backend.",
      };
    }
  },
};
