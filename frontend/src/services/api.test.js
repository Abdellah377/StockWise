import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import api from "./api.js";


describe("authenticated API client", () => {
  beforeEach(() => {
    api.clearAccessToken();
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    ));
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("adds the in-memory bearer token to protected requests", async () => {
    api.setAccessToken("memory-only-token");

    await api.get("/api/ingredients");

    const [, options] = fetch.mock.calls[0];
    expect(options.headers.Authorization).toBe("Bearer memory-only-token");
  });

  it("does not attach a bearer token to public authentication requests", async () => {
    api.setAccessToken("memory-only-token");

    await api.get("/api/auth/status", { auth: false });

    const [, options] = fetch.mock.calls[0];
    expect(options.headers.Authorization).toBeUndefined();
  });
});
