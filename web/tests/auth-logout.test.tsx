import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

let authCallback: ((user: { uid: string; email: string; displayName: string } | null) => void) | null = null;
const firebaseSignOutMock = vi.fn(async () => {
  authCallback?.(null);
});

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
  signOut: () => firebaseSignOutMock(),
  updateProfile: vi.fn(),
}));

vi.mock("firebase/firestore", () => ({
  collection: vi.fn(),
  deleteDoc: vi.fn(),
  doc: vi.fn(),
  getDocs: vi.fn(async () => ({ docs: [] })),
  orderBy: vi.fn(),
  query: vi.fn(),
  setDoc: vi.fn(),
  updateDoc: vi.fn(),
}));

vi.mock("@/lib/firebase", () => ({
  isFirebaseConfigured: true,
  getFirebaseAuth: () => ({}),
  getFirebaseDb: () => null,
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/",
}));

vi.mock("@/lib/copy", () => ({
  useCopy: () => ({
    t: (key: string) => key,
    raw: () => undefined,
    loaded: true,
    error: false,
  }),
}));

const getWorkspaceMock = vi.fn();
vi.mock("@/lib/api", () => ({
  getHealth: vi.fn(async () => ({
    status: "ok",
    narration_model: "claude-sonnet-5-5",
    chat_model: "claude-haiku-5-5",
    number_mode: "literal",
    prompt_versions: { narrate: "v1", chat: "v1" },
  })),
  getWorkspace: (...args: unknown[]) => getWorkspaceMock(...args),
  deleteWorkspace: vi.fn(),
}));

vi.mock("recharts", () => ({
  ResponsiveContainer: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  AreaChart: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  BarChart: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Area: () => null,
  Bar: () => null,
  CartesianGrid: () => null,
  Tooltip: () => null,
  XAxis: () => null,
  YAxis: () => null,
}));

import { AuthProvider, useAuth } from "@/lib/auth-context";
import { AuthModal } from "@/components/auth/auth-modal";
import { OverviewView } from "@/components/overview/overview-view";

function AuthControls() {
  const { user, records, saveDocumentRecord, signOut } = useAuth();
  return (
    <div>
      <span data-testid="auth-user">{user?.email ?? "signed-out"}</span>
      <span data-testid="record-count">{records.length}</span>
      <button
        type="button"
        onClick={() =>
          void saveDocumentRecord({
            workspaceId: "ws-secret",
            businessName: "Acme Bakery",
            periodLabel: "Nov 2025",
            status: "draft",
            accountantToken: "tok-123",
            clientToken: null,
            findingsCount: 1,
            highFindingsCount: 1,
            headlineMetricLabel: "Net Cash",
            headlineMetricValue: "$42,000",
            source: "upload",
            createdAt: "2026-12-01T00:00:00Z",
            updatedAt: "2026-12-01T00:00:00Z",
          })
        }
      >
        Create Doc
      </button>
      <button type="button" onClick={() => void signOut()}>
        Sign Out Now
      </button>
    </div>
  );
}

describe("Logout data isolation", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    getWorkspaceMock.mockResolvedValue({
      workspace_id: "ws-secret",
      status: "generated",
      context: { name: "Acme Bakery" },
      chart_series: [{ month: "2025-11", revenue: 12000, expenses: 9000, cash: 42000 }],
      findings: [{ id: "F01", rule_key: "cash_runway_low", severity: "high" }],
      metrics: {},
      memo: null,
    });
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("clears the credentials each time the account dialog closes", () => {
    const modal = (open: boolean) => <AuthModal open={open} onClose={() => {}} />;
    const { rerender } = render(modal(true));
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "test@example.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "test-password" } });
    rerender(modal(false));
    rerender(modal(true));
    expect(screen.getByLabelText("Email address")).toHaveValue("");
    expect(screen.getByLabelText("Password")).toHaveValue("");
  });

  it("hides all user docs, findings, and tokens immediately on sign-out", async () => {
    window.localStorage.setItem(
      "ct:records:guest",
      JSON.stringify([{ workspaceId: "stale-guest", businessName: "Stale Guest Biz" }]),
    );
    window.sessionStorage.setItem("ct:token:ws-secret", "tok-123");
    window.sessionStorage.setItem("ct:ctoken:ws-secret", "client-123");

    render(
      <AuthProvider>
        <AuthControls />
        <OverviewView />
      </AuthProvider>,
    );

    // Simulate signed-in user
    await act(async () => {
      authCallback?.({ uid: "user-1", email: "cpa@firm.com", displayName: "Alex CPA" });
    });

    // Create a document while signed in
    fireEvent.click(screen.getByText("Create Doc"));

    await waitFor(() => {
      expect(screen.getByTestId("record-count")).toHaveTextContent("1");
      expect(screen.getAllByText("Acme Bakery").length).toBeGreaterThan(0);
    });
    expect(await screen.findByText("cash_runway_low")).toBeInTheDocument();

    // Sign out
    fireEvent.click(screen.getByText("Sign Out Now"));

    await waitFor(() => {
      expect(screen.getByTestId("auth-user")).toHaveTextContent("signed-out");
      expect(screen.getByTestId("record-count")).toHaveTextContent("0");
    });

    // Neither the logged-in business name nor its findings remain rendered
    expect(screen.queryByText("Acme Bakery")).not.toBeInTheDocument();
    expect(screen.queryByText("cash_runway_low")).not.toBeInTheDocument();
    expect(screen.queryByText("Stale Guest Biz")).not.toBeInTheDocument();
    expect(screen.getByText("No financial reports loaded yet")).toBeInTheDocument();

    // Guest localStorage and accountant sessionStorage tokens are cleared
    expect(window.localStorage.getItem("ct:records:guest")).toBeNull();
    expect(window.sessionStorage.getItem("ct:token:ws-secret")).toBeNull();
    expect(window.sessionStorage.getItem("ct:ctoken:ws-secret")).toBeNull();

    // Attempting to save while logged out does not expose any record
    fireEvent.click(screen.getByText("Create Doc"));
    expect(screen.getByTestId("record-count")).toHaveTextContent("0");
    expect(window.localStorage.getItem("ct:records:guest")).toBeNull();
  });
});
