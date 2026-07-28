import { afterEach, describe, expect, it, vi } from "vitest";

import { api, ApiError } from "@/services/api-client";

describe("API error handling", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("formats FastAPI validation errors for users", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(
      JSON.stringify({
        detail: [
          { loc: ["body", "subject"], msg: "Field required", type: "missing" },
          { loc: ["body", "tone"], msg: "Input should be valid", type: "enum" },
        ],
      }),
      { status: 422, headers: { "Content-Type": "application/json" } },
    )));

    await expect(api("/invalid")).rejects.toMatchObject({
      message: "Field required; Input should be valid",
      status: 422,
    } satisfies Partial<ApiError>);
  });
});
