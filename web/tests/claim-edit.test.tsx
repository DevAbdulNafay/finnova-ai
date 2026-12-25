import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

// Copy is replaced with a passthrough so tests assert on keys/tokens, not wording.
vi.mock("@/lib/copy", () => ({
  useCopy: () => ({
    t: (key: string, vars?: Record<string, string | number>) =>
      vars?.token !== undefined ? `${key}:${vars.token}` : key,
    raw: () => undefined,
    loaded: true,
    error: false,
  }),
}));

const editClaim = vi.fn();
const verifyClaim = vi.fn();
const approveMemo = vi.fn();
vi.mock("@/lib/api", () => ({
  editClaim: (...args: unknown[]) => editClaim(...args),
  verifyClaim: (...args: unknown[]) => verifyClaim(...args),
  approveMemo: (...args: unknown[]) => approveMemo(...args),
}));

import { ApprovePanel } from "@/components/review/approve-panel";
import { ClaimEditor } from "@/components/review/claim-editor";
import type { ClaimState } from "@/components/review/types";

const claim: ClaimState = {
  id: "headline",
  text: "Sales rose 10%.",
  spans: [],
  status: "verified",
  findingIds: [],
  metricIds: [],
};

afterEach(() => {
  vi.clearAllMocks();
});

describe("ClaimEditor", () => {
  it("shows a violation when an edit does not verify, and reports it upward", async () => {
    editClaim.mockResolvedValue({
      ok: false,
      violations: [{ code: "UNKNOWN_NUMBER", claim_id: "headline", token: "9.5%", excerpt: "9.5%" }],
      spans: [],
    });
    const onViolations = vi.fn();

    render(
      <ClaimEditor
        claim={claim}
        workspaceId="w1"
        token="tok"
        onSaved={vi.fn()}
        onViolations={onViolations}
        onCancel={vi.fn()}
      />,
    );

    const textarea = screen.getByLabelText("ui.review.edit");
    fireEvent.change(textarea, { target: { value: "Sales rose 9.5%." } });
    fireEvent.click(screen.getByText("ui.review.save"));

    // The offending token is shown inline and the violation is bubbled up so
    // the Approve button can be disabled by the parent.
    expect(await screen.findByText(/ui\.review\.violations\.UNKNOWN_NUMBER:9\.5%/)).toBeInTheDocument();
    await waitFor(() =>
      expect(onViolations).toHaveBeenCalledWith("headline", [
        expect.objectContaining({ code: "UNKNOWN_NUMBER", token: "9.5%" }),
      ]),
    );
  });

  it("saves a clean edit and clears the claim's violations", async () => {
    editClaim.mockResolvedValue({
      ok: true,
      id: "headline",
      text: "Sales rose 10%.",
      status: "edited_verified",
      spans: [],
      approval_cleared: true,
    });
    const onSaved = vi.fn();
    const onViolations = vi.fn();

    render(
      <ClaimEditor
        claim={claim}
        workspaceId="w1"
        token="tok"
        onSaved={onSaved}
        onViolations={onViolations}
        onCancel={vi.fn()}
      />,
    );

    fireEvent.change(screen.getByLabelText("ui.review.edit"), {
      target: { value: "Sales rose 10% this year." },
    });
    fireEvent.click(screen.getByText("ui.review.save"));

    await waitFor(() => expect(onViolations).toHaveBeenCalledWith("headline", []));
    expect(onSaved).toHaveBeenCalledWith(
      expect.objectContaining({ status: "edited_verified", text: "Sales rose 10%." }),
    );
  });
});

describe("ApprovePanel", () => {
  it("requires a separate decision before releasing overridden figures", async () => {
    approveMemo.mockResolvedValueOnce({ ok: false, reason: "confirmation_required", claims: ["headline"] });
    approveMemo.mockResolvedValueOnce({ ok: true, client_token: "client" });
    const approved = vi.fn();
    render(<ApprovePanel workspaceId="w" token="tok" hasUnresolved={false}
      approvedBy={null} clientToken={null} onApproved={approved} />);
    fireEvent.change(screen.getByLabelText("ui.approve.name_label"), { target: { value: "Pat" } });
    fireEvent.click(screen.getByLabelText("ui.approve.review_checkbox"));
    fireEvent.click(screen.getByText("ui.approve.button"));
    const confirm = await screen.findByLabelText("ui.approve.confirm_overrides");
    expect(approveMemo).toHaveBeenCalledTimes(1);
    expect(approved).not.toHaveBeenCalled();
    fireEvent.click(confirm);
    fireEvent.click(screen.getByText("ui.approve.button"));
    await waitFor(() => expect(approved).toHaveBeenCalledWith("Pat", "client"));
  });

  it("disables Approve while a figure is unresolved", () => {
    render(
      <ApprovePanel
        workspaceId="w1"
        token="tok"
        hasUnresolved
        approvedBy={null}
        clientToken={null}
        onApproved={vi.fn()}
      />,
    );
    fireEvent.change(screen.getByLabelText("ui.approve.name_label"), {
      target: { value: "Dana" },
    });
    fireEvent.click(screen.getByLabelText("ui.approve.review_checkbox"));

    expect(screen.getByText("ui.approve.button")).toBeDisabled();
    expect(screen.getByText("ui.approve.blocked_violations")).toBeInTheDocument();
  });

  it("enables Approve once name and review are set and nothing is unresolved", () => {
    render(
      <ApprovePanel
        workspaceId="w1"
        token="tok"
        hasUnresolved={false}
        approvedBy={null}
        clientToken={null}
        onApproved={vi.fn()}
      />,
    );
    expect(screen.getByText("ui.approve.button")).toBeDisabled();

    fireEvent.change(screen.getByLabelText("ui.approve.name_label"), {
      target: { value: "Dana" },
    });
    fireEvent.click(screen.getByLabelText("ui.approve.review_checkbox"));

    expect(screen.getByText("ui.approve.button")).toBeEnabled();
  });
});
