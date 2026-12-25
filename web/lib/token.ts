/**
 * Access tokens live in the URL fragment (`#t=...`), which browsers never send
 * to the server (docs/UI_SPEC.md section 3). The web app reads the fragment on
 * load, keeps the token in sessionStorage for the tab, and sends it in the
 * X-Accountant-Token header. Nothing but the token is kept in browser storage.
 */

const PREFIX = "ct:token:";
// Client tokens are stored under a distinct prefix so that opening a client link
// (/c/[id]#t=...) in the same browser as the accountant link (/w/[id]/review) for
// the same workspace id does not clobber the accountant token, or vice versa.
const CLIENT_PREFIX = "ct:ctoken:";

/** Read `t=` from the current URL fragment, if present. */
export function readTokenFromHash(): string | null {
  if (typeof window === "undefined") return null;
  const hash = window.location.hash.replace(/^#/, "");
  if (!hash) return null;
  const params = new URLSearchParams(hash);
  return params.get("t");
}

export function storeToken(workspaceId: string, token: string): void {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.setItem(PREFIX + workspaceId, token);
  } catch {
    /* storage may be unavailable; the in-memory token still works this load */
  }
}

export function getToken(workspaceId: string): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.sessionStorage.getItem(PREFIX + workspaceId);
  } catch {
    return null;
  }
}

export function clearToken(workspaceId: string): void {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.removeItem(PREFIX + workspaceId);
  } catch {
    /* ignore */
  }
}

/** Remove all stored accountant workspace tokens from sessionStorage (e.g. on sign-out). */
export function clearAllAccountantTokens(): void {
  if (typeof window === "undefined") return;
  try {
    const toDelete: string[] = [];
    for (let i = 0; i < window.sessionStorage.length; i++) {
      const key = window.sessionStorage.key(i);
      if (key && (key.startsWith(PREFIX) || key.startsWith(CLIENT_PREFIX))) {
        toDelete.push(key);
      }
    }
    for (const key of toDelete) {
      window.sessionStorage.removeItem(key);
    }
  } catch {
    /* ignore */
  }
}

/** Remove the token fragment from the address bar without a navigation. */
export function stripTokenFromUrl(): void {
  if (typeof window === "undefined") return;
  const { pathname, search } = window.location;
  window.history.replaceState(null, "", pathname + search);
}

/**
 * Resolve the token for a workspace on page load: a fresh `#t=` fragment wins and
 * is persisted (then stripped from the URL); otherwise fall back to sessionStorage.
 */
export function resolveToken(workspaceId: string): string | null {
  const fromHash = readTokenFromHash();
  if (fromHash) {
    storeToken(workspaceId, fromHash);
    stripTokenFromUrl();
    return fromHash;
  }
  return getToken(workspaceId);
}

// --- client tokens (separate namespace) --------------------------------------

export function storeClientToken(workspaceId: string, token: string): void {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.setItem(CLIENT_PREFIX + workspaceId, token);
  } catch {
    /* storage may be unavailable; the in-memory token still works this load */
  }
}

export function getClientToken(workspaceId: string): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.sessionStorage.getItem(CLIENT_PREFIX + workspaceId);
  } catch {
    return null;
  }
}

export function clearClientToken(workspaceId: string): void {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.removeItem(CLIENT_PREFIX + workspaceId);
  } catch {
    /* Storage may be disabled. */
  }
}

/** Resolve the client token for a workspace: a fresh `#t=` wins and is persisted. */
export function resolveClientToken(workspaceId: string): string | null {
  const fromHash = readTokenFromHash();
  if (fromHash) {
    storeClientToken(workspaceId, fromHash);
    stripTokenFromUrl();
    return fromHash;
  }
  return getClientToken(workspaceId);
}
