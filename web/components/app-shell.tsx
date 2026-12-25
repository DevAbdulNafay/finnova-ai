"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import {
  BarChart3,
  Bell,
  CheckSquare,
  ChevronRight,
  ExternalLink,
  FileSpreadsheet,
  FileText,
  Globe,
  LayoutDashboard,
  Menu,
  MessageSquare,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
  User as UserIcon,
  Users,
  X,
} from "lucide-react";

import { AuthModal } from "@/components/auth/auth-modal";
import { deleteWorkspace, getHealth, NotFoundError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { useCopy } from "@/lib/copy";
import { clearClientToken, clearToken } from "@/lib/token";

export interface WorkspaceSummary {
  id: string;
  name: string;
  hasMemo: boolean;
  approved: boolean;
  token: string | null;
}

export type StepState = "done" | "current" | "todo";

export interface PipelineStep {
  label: string;
  state: StepState;
}

type T = (key: string, vars?: Record<string, string | number>) => string;

/** The four pipeline stages for a workspace, computed from its status flags. */
export function buildSteps(workspace: WorkspaceSummary, t: T): PipelineStep[] {
  return [
    { label: t("ui.sidebar.steps.set_up"), state: "done" },
    { label: t("ui.sidebar.steps.generated"), state: workspace.hasMemo ? "done" : "todo" },
    {
      label: t("ui.sidebar.steps.reviewed"),
      state: workspace.approved ? "done" : workspace.hasMemo ? "current" : "todo",
    },
    { label: t("ui.sidebar.steps.approved"), state: workspace.approved ? "done" : "todo" },
  ];
}

interface NavItem {
  label: string;
  href: string;
  icon: typeof LayoutDashboard;
  match: (pathname: string) => boolean;
  badge?: number;
}

function ApiStatusPill() {
  const [ok, setOk] = useState<boolean | null>(null);
  useEffect(() => {
    let cancelled = false;
    getHealth()
      .then(() => !cancelled && setOk(true))
      .catch(() => !cancelled && setOk(false));
    return () => {
      cancelled = true;
    };
  }, []);
  const dot = ok === null ? "bg-muted" : ok ? "bg-verified" : "bg-danger";
  const label = ok === null ? "Checking" : ok ? "Engine Ready" : "API Offline";
  return (
    <span
      title={label}
      className="border-line bg-surface hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium text-[#686b78] lg:inline-flex"
    >
      <span className={`h-2 w-2 rounded-full ${dot}`} />
      {label}
    </span>
  );
}

/**
 * Premium Financial Intelligence SaaS Application Shell:
 * - Dark charcoal collapsible left sidebar (#1C1D22) with full navigation
 * - Top header with contextual breadcrumb, global search, notifications, profile, and Upload Report CTA
 * - Responsive mobile drawer
 */
export function AppShell({
  workspace,
  pageTitle,
  breadcrumb,
  children,
}: {
  workspace?: WorkspaceSummary;
  pageTitle?: string;
  breadcrumb?: string;
  children: ReactNode;
}) {
  const { t } = useCopy();
  const { user, records, removeDocumentRecord } = useAuth();
  const router = useRouter();
  const pathname = usePathname() ?? "/";

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [authOpen, setAuthOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [deleting, setDeleting] = useState(false);

  const hash = workspace?.token ? `#t=${workspace.token}` : "";
  const activeMemoHref = workspace ? `/w/${workspace.id}/review${hash}` : "/memo";
  const activeLabHref = workspace ? `/w/${workspace.id}/lab${hash}` : "/verification";

  const draftCount = records.filter((r) => r.status === "draft").length;

  const navItems: NavItem[] = useMemo(
    () => [
      {
        label: "Overview",
        href: "/",
        icon: LayoutDashboard,
        match: (p) => p === "/",
      },
      {
        label: "Clients",
        href: "/clients",
        icon: Users,
        match: (p) => p.startsWith("/clients"),
      },
      {
        label: "Financial Reports",
        href: "/reports",
        icon: FileSpreadsheet,
        match: (p) => p.startsWith("/reports") || p.startsWith("/documents"),
      },
      {
        label: "Analytics",
        href: "/analytics",
        icon: BarChart3,
        match: (p) => p.startsWith("/analytics"),
      },
      {
        label: "AI Insights",
        href: "/insights",
        icon: Sparkles,
        match: (p) => p.startsWith("/insights"),
      },
      {
        label: "Memo Studio",
        href: activeMemoHref,
        icon: FileText,
        match: (p) => p.startsWith("/memo") || p.includes("/review"),
      },
      {
        label: "Verification Center",
        href: activeLabHref,
        icon: ShieldCheck,
        match: (p) => p.startsWith("/verification") || p.includes("/lab"),
      },
      {
        label: "Approvals",
        href: "/approvals",
        icon: CheckSquare,
        match: (p) => p.startsWith("/approvals"),
        badge: draftCount > 0 ? draftCount : undefined,
      },
      {
        label: "Client Portal",
        href: "/portal",
        icon: Globe,
        match: (p) => p.startsWith("/portal") || p.startsWith("/c/"),
      },
      {
        label: "AI Chat",
        href: "/chat",
        icon: MessageSquare,
        match: (p) => p.startsWith("/chat"),
      },
      {
        label: "Settings",
        href: "/settings",
        icon: Settings,
        match: (p) => p.startsWith("/settings") || p.startsWith("/how-it-works"),
      },
    ],
    [activeMemoHref, activeLabHref, draftCount],
  );

  const inferredTitle =
    pageTitle ??
    navItems.find((item) => item.match(pathname))?.label ??
    (workspace?.name || "Workspace");

  const searchMatches = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return [];
    return records
      .filter(
        (r) =>
          r.businessName.toLowerCase().includes(q) ||
          r.periodLabel.toLowerCase().includes(q) ||
          r.workspaceId.toLowerCase().includes(q),
      )
      .slice(0, 5);
  }, [records, searchQuery]);

  async function onDeleteWorkspace() {
    if (!workspace) return;
    if (!window.confirm(t("ui.sidebar.delete_confirm"))) return;
    setDeleting(true);
    try {
      await deleteWorkspace(workspace.id, workspace.token);
    } catch (error) {
      if (!(error instanceof NotFoundError)) {
        setDeleting(false);
        window.alert(t("ui.sidebar.delete_failed"));
        return;
      }
    }
    await removeDocumentRecord(workspace.id);
    clearToken(workspace.id);
    clearClientToken(workspace.id);
    router.push("/");
  }

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-[#1c1d22] text-[#f8f7f4]">
      <div>
        {/* Brand Header */}
        <div className="flex items-center justify-between border-b border-white/10 px-4 py-4">
          <Link href="/" className="flex items-center gap-2.5 overflow-hidden">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#e9e5f4] text-xs font-bold text-[#202126]">
              CT
            </span>
            {!collapsed && (
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold tracking-tight text-white">
                  Client Translator
                </p>
                <p className="truncate text-[11px] text-white/55">Financial Intelligence</p>
              </div>
            )}
          </Link>
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="hidden h-7 w-7 items-center justify-center rounded-lg text-white/60 transition-colors hover:bg-white/10 hover:text-white lg:flex"
          >
            {collapsed ? (
              <PanelLeftOpen className="h-4 w-4" />
            ) : (
              <PanelLeftClose className="h-4 w-4" />
            )}
          </button>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
            className="flex h-7 w-7 items-center justify-center rounded-lg text-white/70 hover:bg-white/10 lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Active Workspace Pill (when inside a workspace) */}
        {workspace && !collapsed && (
          <div className="mx-3 mt-3 rounded-xl border border-white/10 bg-white/5 px-3 py-2.5">
            <p className="text-[10px] font-medium uppercase tracking-wider text-white/50">
              Active Client
            </p>
            <p className="mt-0.5 truncate text-xs font-semibold text-white">
              {workspace.name || "Untitled Business"}
            </p>
            <div className="mt-2 flex items-center justify-between text-[11px]">
              <span
                className={`rounded-full px-2 py-0.5 font-medium ${
                  workspace.approved
                    ? "bg-[#e5efe7] text-[#245c3e]"
                    : "bg-[#f8e8df] text-[#8c4a2f]"
                }`}
              >
                {workspace.approved ? "Approved" : "In Review"}
              </span>
              <button
                type="button"
                onClick={onDeleteWorkspace}
                disabled={deleting}
                className="text-white/50 transition-colors hover:text-red-300 disabled:opacity-40"
                title="Delete workspace"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}

        {/* Navigation Links */}
        <nav aria-label="Primary" className="mt-3 space-y-0.5 px-2.5">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = item.match(pathname);
            return (
              <Link
                key={item.label}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                title={collapsed ? item.label : undefined}
                aria-current={active ? "page" : undefined}
                className={`flex items-center justify-between rounded-xl px-3 py-2 text-[13px] font-medium transition-colors ${
                  active
                    ? "bg-[#e9e5f4] text-[#202126] shadow-xs"
                    : "text-white/70 hover:bg-white/8 hover:text-white"
                }`}
              >
                <span className="flex min-w-0 items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </span>
                {!collapsed && item.badge !== undefined && (
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                      active ? "bg-[#202126] text-white" : "bg-[#f8e8df] text-[#8c4a2f]"
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>
      </div>

      {/* Bottom Accountant Card */}
      <div className="border-t border-white/10 p-3">
        <button
          type="button"
          onClick={() => setAuthOpen(true)}
          className="flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-left transition-colors hover:bg-white/8"
        >
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#e9e5f4] text-xs font-bold text-[#202126]">
            {user ? (
              (user.displayName ?? user.email ?? "A").slice(0, 1).toUpperCase()
            ) : (
              <UserIcon className="h-4 w-4" />
            )}
          </span>
          {!collapsed && (
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-white">
                {user?.displayName || "Accountant"}
              </p>
              <p className="truncate text-[11px] text-white/55">
                {user ? user.email : "Sign in to sync"}
              </p>
            </div>
          )}
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[#f8f7f4] text-[#202126]">
      <div className="flex min-h-screen">
        {/* Desktop Sticky Sidebar */}
        <aside
          className={`no-print sticky top-0 hidden h-screen shrink-0 transition-all duration-200 lg:block ${
            collapsed ? "w-[74px]" : "w-[248px]"
          }`}
        >
          {sidebarContent}
        </aside>

        {/* Mobile Drawer */}
        {mobileOpen && (
          <div className="no-print fixed inset-0 z-50 flex lg:hidden">
            <div
              className="fixed inset-0 bg-black/45"
              onClick={() => setMobileOpen(false)}
              aria-hidden
            />
            <aside className="relative z-10 h-full w-64 shadow-2xl">{sidebarContent}</aside>
          </div>
        )}

        {/* Main Content Column */}
        <div className="flex min-w-0 flex-1 flex-col">
          {/* Top Header */}
          <header className="no-print border-line sticky top-0 z-30 border-b bg-[#f8f7f4]/90 px-4 py-3 backdrop-blur-md sm:px-6">
            <div className="mx-auto flex max-w-[1360px] items-center justify-between gap-3">
              {/* Left: Mobile menu + Breadcrumb & Page Title */}
              <div className="flex min-w-0 items-center gap-3">
                <button
                  type="button"
                  onClick={() => setMobileOpen(true)}
                  aria-label="Open navigation"
                  className="border-line bg-surface flex h-9 w-9 items-center justify-center rounded-xl border text-[#202126] lg:hidden"
                >
                  <Menu className="h-4 w-4" />
                </button>
                <div className="min-w-0">
                  <div className="text-muted flex items-center gap-1 text-[11px] font-medium">
                    <span>Client Translator</span>
                    <ChevronRight className="h-3 w-3" />
                    <span className="truncate">{breadcrumb ?? inferredTitle}</span>
                  </div>
                  <h2 className="truncate text-base font-semibold tracking-tight text-[#202126]">
                    {inferredTitle}
                  </h2>
                </div>
              </div>

              {/* Right: Search + API status + Notifications + Profile + Upload Report CTA */}
              <div className="flex items-center gap-2.5">
                {/* Global Search */}
                <div className="relative hidden md:block">
                  <label className="border-line bg-surface flex w-56 items-center gap-2 rounded-xl border px-3 py-1.5 focus-within:border-[#202126] lg:w-64">
                    <Search className="text-muted h-3.5 w-3.5 shrink-0" />
                    <input
                      type="search"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.currentTarget.value)}
                      placeholder="Search clients or reports..."
                      className="w-full bg-transparent text-xs text-[#202126] placeholder:text-[#686b78] outline-none"
                    />
                  </label>
                  {searchMatches.length > 0 && (
                    <div className="border-line bg-surface absolute right-0 mt-1.5 w-72 rounded-2xl border p-2 shadow-xl">
                      <p className="text-muted px-2 py-1 text-[10px] font-semibold uppercase">
                        Matching Workspaces
                      </p>
                      {searchMatches.map((rec) => (
                        <Link
                          key={rec.workspaceId}
                          href={`/w/${rec.workspaceId}/review${
                            rec.accountantToken ? `#t=${rec.accountantToken}` : ""
                          }`}
                          onClick={() => setSearchQuery("")}
                          className="hover:bg-surface-2 flex items-center justify-between rounded-xl px-2.5 py-2 text-xs"
                        >
                          <span className="truncate font-medium text-[#202126]">
                            {rec.businessName}
                          </span>
                          <ExternalLink className="text-muted h-3.5 w-3.5 shrink-0" />
                        </Link>
                      ))}
                    </div>
                  )}
                </div>

                <ApiStatusPill />

                {/* Notification Center */}
                <div className="relative">
                  <button
                    type="button"
                    onClick={() => setNotifOpen((prev) => !prev)}
                    aria-label="Notification center"
                    className="border-line bg-surface relative flex h-9 w-9 items-center justify-center rounded-xl border text-[#202126] transition-colors hover:bg-[#f2f1ec]"
                  >
                    <Bell className="h-4 w-4" />
                    {draftCount > 0 && (
                      <span className="bg-danger absolute top-1.5 right-1.5 h-2 w-2 rounded-full ring-2 ring-white" />
                    )}
                  </button>
                  {notifOpen && (
                    <div className="border-line bg-surface absolute right-0 mt-2 w-80 rounded-2xl border p-4 shadow-xl">
                      <div className="mb-2.5 flex items-center justify-between">
                        <span className="text-xs font-semibold text-[#202126]">
                          Notification Center
                        </span>
                        <span className="rounded-full bg-[#e9e5f4] px-2 py-0.5 text-[11px] font-medium text-[#4b3f72]">
                          {draftCount} pending
                        </span>
                      </div>
                      {records.length === 0 ? (
                        <p className="text-muted text-xs">
                          No reports processed yet. Upload a P&amp;L and Balance Sheet to begin.
                        </p>
                      ) : (
                        <ul className="space-y-1.5">
                          {records.slice(0, 4).map((rec) => (
                            <li key={rec.workspaceId}>
                              <Link
                                href={`/w/${rec.workspaceId}/review${
                                  rec.accountantToken ? `#t=${rec.accountantToken}` : ""
                                }`}
                                onClick={() => setNotifOpen(false)}
                                className="hover:bg-surface-2 flex items-center justify-between rounded-xl px-2.5 py-2 text-xs"
                              >
                                <div className="min-w-0">
                                  <p className="truncate font-medium text-[#202126]">
                                    {rec.businessName}
                                  </p>
                                  <p className="text-muted text-[11px]">
                                    {rec.highFindingsCount} high findings · {rec.periodLabel}
                                  </p>
                                </div>
                                <span
                                  className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-medium ${
                                    rec.status === "approved"
                                      ? "bg-[#e5efe7] text-[#245c3e]"
                                      : "bg-[#f8e8df] text-[#8c4a2f]"
                                  }`}
                                >
                                  {rec.status === "approved" ? "Approved" : "Review"}
                                </span>
                              </Link>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                </div>

                {/* Profile Button */}
                <button
                  type="button"
                  onClick={() => setAuthOpen(true)}
                  aria-label="Accountant profile"
                  className="border-line bg-surface hidden h-9 items-center gap-2 rounded-xl border pr-3 pl-1.5 text-xs font-medium text-[#202126] transition-colors hover:bg-[#f2f1ec] sm:flex"
                >
                  <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-[#e9e5f4] text-[11px] font-bold text-[#4b3f72]">
                    {user ? (
                      (user.displayName ?? user.email ?? "A").slice(0, 1).toUpperCase()
                    ) : (
                      <UserIcon className="h-3.5 w-3.5" />
                    )}
                  </span>
                  <span className="max-w-[90px] truncate">
                    {user ? user.displayName?.split(" ")[0] || "Account" : "Sign in"}
                  </span>
                </button>

                {/* Prominent Upload Report CTA */}
                <Link
                  href="/reports?mode=upload"
                  className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-[#202126] px-3.5 text-xs font-semibold text-white shadow-xs transition-colors hover:bg-[#32343c]"
                >
                  <Upload className="h-3.5 w-3.5" />
                  <span>Upload Report</span>
                </Link>
              </div>
            </div>
          </header>

          {/* Page Body */}
          <main className="flex-1">{children}</main>
        </div>
      </div>

      <AuthModal open={authOpen} onClose={() => setAuthOpen(false)} />
    </div>
  );
}
