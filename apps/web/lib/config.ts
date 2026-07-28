export const applicationName =
  process.env.NEXT_PUBLIC_APP_NAME ?? "AI Email Automation and Quotation Agent";

export const backendUrl =
  process.env.BACKEND_URL ??
  process.env.NEXT_PUBLIC_BACKEND_URL ??
  "http://localhost:8000";
