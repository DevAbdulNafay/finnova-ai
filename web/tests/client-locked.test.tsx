import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

// Copy is a passthrough so tests assert on keys, not wording.
vi.mock("@/lib/copy", () => ({
  useCopy: () => ({
    t: (key: string) => key,
    raw: () => undefined,
    loaded: true,
    error: false,
  }),
}));

vi.mock("@/lib/token", () => ({
  resolveClientToken: () => "client-token",
}));

const getPublicStatus = vi.fn();
const getClientView = vi.fn();
vi.mock("@/lib/api", () => ({
  getPublicStatus: (...a: unknown[]) => getPublicStatus(...a),
  getClientView: (...a: unknown[]) => getClientView(...a),
  downloadClientExport: vi.fn(),
  postChat: vi.fn(),
  NotFoundError: class NotFoundError extends Error {},
}));

import { ClientView } from "@/components/client/client-view";
import { NotFoundError } from "@/lib/api";

afterEach(() => vi.clearAllMocks());

describe("Client page lock", () => {
  it("shows the locked message before approval and does not fetch client data", async () => {
    getPublicStatus.mockResolvedValue({ approved: false });

    render(<ClientView id="w1" />);

    expect(await screen.findByText("locked_message")).toBeInTheDocument();
    expect(getClientView).not.toHaveBeenCalled();
  });

  it("shows not-found when the public status reports approved but the token is wrong", async () => {
    getPublicStatus.mockResolvedValue({ approved: true });
    getClientView.mockRejectedValue(new NotFoundError());

    render(<ClientView id="w1" />);

    await waitFor(() => expect(screen.getByText("ui.not_found")).toBeInTheDocument());
  });
});
