export const env = {
  apiBaseUrl:
    process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/+$/, "") ||
    "http://localhost:8000/api/v1",
  wsBaseUrl:
    process.env.NEXT_PUBLIC_WS_BASE_URL?.replace(/\/+$/, "") ||
    "ws://localhost:8000/api/v1",
  enableMockMode: process.env.NEXT_PUBLIC_ENABLE_MOCK_MODE === "true",
  appName: process.env.NEXT_PUBLIC_APP_NAME || "PROJECT GENESIS",
  appEnv: process.env.NEXT_PUBLIC_APP_ENV || "development",
} as const;
