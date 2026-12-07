import { env } from "@/config/env";
import { apiClient } from "./api-client";
import { mockAdapter } from "./mock/mock-adapter";
import type { NotificationItem, NotificationPreferences } from "@/types";

export const notificationService = {
  async listNotifications(): Promise<NotificationItem[]> {
    if (env.enableMockMode) {
      return mockAdapter.listNotifications();
    }
    const { data } = await apiClient.get<NotificationItem[]>("/notifications");
    return data;
  },

  async markRead(id: string): Promise<void> {
    if (env.enableMockMode) {
      return mockAdapter.markNotificationRead(id);
    }
    await apiClient.post(`/notifications/${id}/read`);
  },

  async getPreferences(): Promise<NotificationPreferences> {
    if (env.enableMockMode) {
      return mockAdapter.getNotificationPreferences();
    }
    const { data } = await apiClient.get<NotificationPreferences>(
      "/notifications/preferences"
    );
    return data;
  },

  async updatePreferences(
    prefs: NotificationPreferences
  ): Promise<NotificationPreferences> {
    if (env.enableMockMode) {
      return mockAdapter.updateNotificationPreferences(prefs);
    }
    const { data } = await apiClient.put<NotificationPreferences>(
      "/notifications/preferences",
      prefs
    );
    return data;
  },
};
