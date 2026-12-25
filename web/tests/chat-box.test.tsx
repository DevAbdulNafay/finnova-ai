import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/copy", () => ({
  useCopy: () => ({
    t: (key: string) => key,
    raw: (key: string) => (key === "ui.client.suggested" ? ["Why does cash feel tight?"] : undefined),
    loaded: true,
    error: false,
  }),
}));

const postChat = vi.fn();
const getChatHistory = vi.fn();
vi.mock("@/lib/api", () => ({
  postChat: (...a: unknown[]) => postChat(...a),
  getChatHistory: (...a: unknown[]) => getChatHistory(...a),
  NotFoundError: class NotFoundError extends Error {},
}));

import { ChatBox } from "@/components/client/chat-box";

beforeEach(() => {
  getChatHistory.mockReset();
  getChatHistory.mockResolvedValue({ turns: [], questions_left: 20 });
});

afterEach(() => vi.clearAllMocks());

function renderChat(questionsLeft = 20) {
  render(
    <ChatBox
      workspaceId="w1"
      token="client-token"
      initialQuestionsLeft={questionsLeft}
      onNotFound={vi.fn()}
    />,
  );
}

describe("ChatBox", () => {
  it("recovers from a temporary history failure", async () => {
    getChatHistory.mockRejectedValueOnce(new Error("offline"));
    renderChat();
    fireEvent.click(await screen.findByText("ui.client.chat_retry"));
    expect(await screen.findByPlaceholderText("ui.client.chat_placeholder")).toBeEnabled();
    expect(getChatHistory).toHaveBeenCalledTimes(2);
  });

  it.each([429, 503, 500, 422])("keeps failed questions editable after %s", async (status) => {
    postChat.mockResolvedValue({ ok: false, status, exhausted: false });
    renderChat();
    const field = await screen.findByPlaceholderText("ui.client.chat_placeholder");
    fireEvent.change(field, { target: { value: "How much cash?" } });
    fireEvent.click(screen.getByText("ui.client.chat_send"));
    await screen.findByRole("alert");
    expect(field).toHaveValue("How much cash?");
    expect(field).toBeEnabled();
    expect(screen.queryByText("ui.client.no_questions_left")).toBeNull();
  });

  it("renders an answered reply with its source chip in the solid style", async () => {
    postChat.mockResolvedValue({
      ok: true,
      answer: {
        status: "answered",
        text: "Your cash is $20,049.",
        metric_ids: ["M90"],
        finding_ids: [],
        spans: [{ start: 13, end: 20, metric_id: "M90" }],
        metrics: { M90: { key: "cash.last", label: "Cash", period_label: "last month", display: "$20,049" } },
        questions_left: 19,
      },
    });

    renderChat();
    fireEvent.change(await screen.findByPlaceholderText("ui.client.chat_placeholder"), {
      target: { value: "How much cash?" },
    });
    fireEvent.click(screen.getByText("ui.client.chat_send"));

    const answer = await screen.findByTestId("answer-answered");
    expect(answer).toBeInTheDocument();
    // The cited figure is rendered as a traceable chip.
    expect(answer.querySelector(".fig")?.textContent).toBe("$20,049");
  });

  it("renders a blocked refusal in the distinct neutral (dashed) style", async () => {
    postChat.mockResolvedValue({
      ok: true,
      answer: {
        status: "blocked",
        text: "I can't help with that.",
        metric_ids: [],
        finding_ids: [],
        spans: [],
        metrics: {},
        questions_left: 19,
      },
    });

    renderChat();
    fireEvent.change(await screen.findByPlaceholderText("ui.client.chat_placeholder"), {
      target: { value: "Should I take a loan?" },
    });
    fireEvent.click(screen.getByText("ui.client.chat_send"));

    const answer = await screen.findByTestId("answer-blocked");
    expect(answer.className).toContain("border-dashed");
  });

  it("disables input and shows the exhausted message when no questions remain", async () => {
    postChat.mockResolvedValue({ ok: false, status: 429, exhausted: true });
    getChatHistory.mockResolvedValue({ turns: [], questions_left: 0 });

    renderChat(1);
    fireEvent.change(await screen.findByPlaceholderText("ui.client.chat_placeholder"), {
      target: { value: "one more" },
    });
    fireEvent.click(screen.getByText("ui.client.chat_send"));

    await waitFor(() =>
      expect(screen.getByPlaceholderText("ui.client.chat_placeholder")).toBeDisabled(),
    );
  });

  it("restores the stored transcript on load", async () => {
    getChatHistory.mockResolvedValue({
      turns: [
        { role: "user", text: "How much cash?", status: null, spans: [], metrics: {} },
        {
          role: "assistant",
          text: "Your cash is $20,049.",
          status: "answered",
          spans: [{ start: 13, end: 20, metric_id: "M90" }],
          metrics: {
            M90: { key: "cash.last", label: "Cash", period_label: "last month", display: "$20,049" },
          },
        },
      ],
      questions_left: 19,
    });

    renderChat(20);

    expect(await screen.findByText("How much cash?")).toBeInTheDocument();
    const answer = await screen.findByTestId("answer-answered");
    expect(answer.querySelector(".fig")?.textContent).toBe("$20,049");
  });
});
