import { afterEach, describe, expect, it, vi } from "vitest";

describe("backend URL configuration", () => {
  const originalBackendUrl = process.env.BACKEND_URL;
  const originalNextPublicBackendUrl = process.env.NEXT_PUBLIC_BACKEND_URL;

  afterEach(() => {
    if (originalBackendUrl === undefined) delete process.env.BACKEND_URL;
    else process.env.BACKEND_URL = originalBackendUrl;

    if (originalNextPublicBackendUrl === undefined) delete process.env.NEXT_PUBLIC_BACKEND_URL;
    else process.env.NEXT_PUBLIC_BACKEND_URL = originalNextPublicBackendUrl;

    vi.resetModules();
  });

  it("prefers the browser-facing backend URL when both server and public values are set", async () => {
    process.env.BACKEND_URL = "http://backend:8000";
    process.env.NEXT_PUBLIC_BACKEND_URL = "https://api.example.com";

    const { backendUrl } = await import("./config");

    expect(backendUrl).toBe("https://api.example.com");
  });
});
