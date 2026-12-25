import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { HealthCard } from "@/components/health-card";

const health = {
  status: "ok",
  narration_model: "claude-sonnet-5-5",
  chat_model: "claude-haiku-5-5",
  number_mode: "literal",
  prompt_versions: { narrate: "narrate-v1", chat: "chat-v2" },
};

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("HealthCard", () => {
  it("renders the API status from the health response", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: true, json: async () => health }),
    );

    render(<HealthCard />);

    expect(await screen.findByText("claude-sonnet-5-5")).toBeInTheDocument();
    expect(screen.getByText("claude-haiku-5-5")).toBeInTheDocument();
    expect(screen.getByText("literal")).toBeInTheDocument();
    expect(screen.getByText("narrate-v1 / chat-v2")).toBeInTheDocument();
    expect(screen.getByText("ok")).toBeInTheDocument();
  });

  it("shows an error when the API cannot be reached", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));

    render(<HealthCard />);

    expect(await screen.findByText("The API is not reachable.")).toBeInTheDocument();
  });
});
