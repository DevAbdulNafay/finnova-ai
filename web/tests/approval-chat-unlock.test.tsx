import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

let authCallback: ((user: { uid: string; email: string; displayName: string } | null) => void) | null = null;
const setDocMock = vi.fn<(...args: unknown[]) => Promise<void>>().mockResolvedValue(undefined);

vi.mock("firebase/auth", () => ({
  createUserWithEmailAndPassword: vi.fn(),
  GoogleAuthProvider: vi.fn(),
  onAuthStateChanged: vi.fn((_auth, cb) => {
    authCallback = cb;
    return () => {
      authCallback = null;
    };
  }),
  signInWithEmailAndPassword: vi.fn(),
  signInWithPopup: vi.fn(),
  signOut: vi.fn(async () => {
    authCallback?.(null);
  }),
  updateProfile: vi.fn(),
}));

vi.mock("firebase/firestore", () => ({
  collection: vi.fn(),
  deleteDoc: vi.fn(),
  doc: vi.fn((_db, ...parts: string[]) => parts.join("/")),
  getDocs: vi.fn(async () => ({ docs: [] })),
  orderBy: vi.fn(),
  query: vi.fn(),
  setDoc: (...args: unknown[]) => setDocMock(...args),
}));

vi.mock("@/lib/firebase", () => ({
  isFirebaseConfigured: true,
  getFirebaseAuth: () => ({}),
  getFirebaseDb: () => ({}),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/chat",
}));

vi.mock("@/lib/copy", () => ({
  useCopy: () => ({
    t: (key: string) => key,
    raw: () => undefined,
    loaded: true,
    error: false,
  }),
}));

vi.mock("@/lib/api", () => ({
  getHealth: vi.fn(async () => ({
    status: "ok",
    narration_model: "openai/gpt-oss-120b",
    chat_model: "openai/gpt-oss-120b",
    number_mode: "literal",
    prompt_versions: { narrate: "v1", chat: "v1" },
  })),
  deleteWorkspace: vi.fn(),
  getClientView: vi.fn(async () => null),
  postChat: vi.fn(),
  getChatHistory: vi.fn(async () => ({ turns: [], questions_left: 20 })),
  NotFoundError: class NotFoundError extends Error {},
}));

import { AuthProvider, useAuth } from "@/lib/auth-context";
import { ChatWorkspaceView } from "@/components/workspaces/chat-workspace-view";

function WorkflowHarness() {
  const { saveDocumentRecord, markDocumentApproved } = useAuth();
  return (
    <div>
      <button
        type="button"
        onClick={() =>
          void saveDocumentRecord({
            workspaceId: "ws-1",
            businessName: "Test Biz",
            periodLabel: "Oct 2026",
            status: "draft",
            accountantToken: "acc-1",
            clientToken: null,
            findingsCount: 2,
            highFindingsCount: 1,
            headlineMetricLabel: "Cash",
            headlineMetricValue: "$20,000",
            source: "demo",
            createdAt: "2026-12-05T00:00:00Z",
            updatedAt: "2026-12-05T00:00:00Z",
          })
        }
      >
        Create Draft
      </button>
      <button
        type="button"
        onClick={() => void markDocumentApproved("ws-1", "cli-secret-token")}
      >
        Approve Memo
      </button>
      <button
        type="button"
        onClick={() =>
          void saveDocumentRecord({
            workspaceId: "ws-1",
            businessName: "Test Biz",
            periodLabel: "Oct 2026",
            status: "approved",
            accountantToken: "acc-1",
            clientToken: null,
            findingsCount: 2,
            highFindingsCount: 1,
            headlineMetricLabel: "Cash",
            headlineMetricValue: "$20,000",
            source: "upload",
            createdAt: "2026-12-05T01:00:00Z",
            updatedAt: "2026-12-05T01:00:00Z",
          })
        }
      >
        Revisit Review
      </button>
    </div>
  );
}

describe("Approval unlocks AI Chat and preserves clientToken", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    setDocMock.mockClear();
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("unlocks AI Chat on approve and keeps clientToken when Review re-saves", async () => {
    render(
      <AuthProvider>
        <WorkflowHarness />
        <ChatWorkspaceView />
      </AuthProvider>,
    );

    await act(async () => {
      authCallback?.({ uid: "uid-new", email: "abdulnafaydev@gmail.com", displayName: "Nafay" });
    });

    // Initially locked
    expect(screen.getByText("Approve a memo to unlock AI Chat")).toBeInTheDocument();

    // Create draft and approve
    fireEvent.click(screen.getByText("Create Draft"));
    fireEvent.click(screen.getByText("Approve Memo"));

    await waitFor(() => {
      expect(screen.queryByText("Approve a memo to unlock AI Chat")).not.toBeInTheDocument();
      expect(screen.getByPlaceholderText("ui.client.chat_placeholder")).toBeInTheDocument();
    });

    // Revisiting Review with clientToken=null must NOT wipe out clientToken
    fireEvent.click(screen.getByText("Revisit Review"));

    await waitFor(() => {
      expect(screen.queryByText("Approve a memo to unlock AI Chat")).not.toBeInTheDocument();
      expect(screen.getByPlaceholderText("ui.client.chat_placeholder")).toBeInTheDocument();
    });

    // Firestore setDoc was used (not updateDoc) so new accounts never fail on missing docs
    expect(setDocMock).toHaveBeenCalled();
  });
});
