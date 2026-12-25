import {
  collection,
  deleteDoc,
  doc,
  getDocs,
  orderBy,
  query,
  setDoc,
} from "firebase/firestore";

import { getFirebaseDb, isFirebaseConfigured } from "./firebase";

export interface UserDocumentRecord {
  workspaceId: string;
  businessName: string;
  periodLabel: string;
  status: "draft" | "approved";
  accountantToken: string | null;
  clientToken: string | null;
  findingsCount: number;
  highFindingsCount: number;
  headlineMetricLabel: string;
  headlineMetricValue: string;
  source: "demo" | "upload";
  createdAt: string;
  updatedAt: string;
}

const LOCAL_KEY_PREFIX = "ct:records:";
const UNSYNCED_KEY_PREFIX = "ct:unsynced:";
const SYNCED_ONCE_PREFIX = "ct:syncedOnce:";

function localKey(uid: string | null): string {
  return `${LOCAL_KEY_PREFIX}${uid ?? "guest"}`;
}

function unsyncedKey(uid: string): string {
  return `${UNSYNCED_KEY_PREFIX}${uid}`;
}

function hasSyncedOnce(uid: string): boolean {
  if (typeof window === "undefined") return true;
  try {
    return window.localStorage.getItem(`${SYNCED_ONCE_PREFIX}${uid}`) === "1";
  } catch {
    return true;
  }
}

function markSyncedOnce(uid: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(`${SYNCED_ONCE_PREFIX}${uid}`, "1");
  } catch {
    /* ignore */
  }
}

function readLocalRecords(uid: string | null): UserDocumentRecord[] {
  if (typeof window === "undefined") return [];
  try {
    const storage = !uid && isFirebaseConfigured ? window.sessionStorage : window.localStorage;
    const raw = storage.getItem(localKey(uid));
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as UserDocumentRecord[]) : [];
  } catch {
    return [];
  }
}

function writeLocalRecords(uid: string | null, records: UserDocumentRecord[]): void {
  if (typeof window === "undefined") return;
  try {
    const storage = !uid && isFirebaseConfigured ? window.sessionStorage : window.localStorage;
    storage.setItem(localKey(uid), JSON.stringify(records));
  } catch {
    /* ignore storage quota errors */
  }
}

function readUnsyncedIds(uid: string): Set<string> {
  if (typeof window === "undefined") return new Set();
  try {
    const raw = window.localStorage.getItem(unsyncedKey(uid));
    const parsed = raw ? JSON.parse(raw) : [];
    return new Set(Array.isArray(parsed) ? (parsed as string[]) : []);
  } catch {
    return new Set();
  }
}

function writeUnsyncedIds(uid: string, ids: Set<string>): void {
  if (typeof window === "undefined") return;
  try {
    if (ids.size === 0) {
      window.localStorage.removeItem(unsyncedKey(uid));
    } else {
      window.localStorage.setItem(unsyncedKey(uid), JSON.stringify([...ids]));
    }
  } catch {
    /* ignore */
  }
}

function markUnsynced(uid: string, workspaceId: string): void {
  const ids = readUnsyncedIds(uid);
  ids.add(workspaceId);
  writeUnsyncedIds(uid, ids);
}

function clearUnsynced(uid: string, workspaceId: string): void {
  const ids = readUnsyncedIds(uid);
  if (ids.delete(workspaceId)) {
    writeUnsyncedIds(uid, ids);
  }
}

function formatSyncError(err: unknown): string {
  const code =
    typeof err === "object" && err !== null && "code" in err
      ? String((err as { code?: unknown }).code ?? "")
      : "";
  if (code.includes("permission-denied")) {
    return "Firestore permission denied — publish firestore.rules in Firebase Console so reports sync across browsers.";
  }
  if (err instanceof Error && err.message) {
    return `Cloud sync unavailable (${err.message})`;
  }
  return "Cloud sync unavailable — showing browser-local records only.";
}

/** Remove any guest-scoped records from localStorage so logged-out sessions see nothing. */
export function clearGuestRecords(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(localKey(null));
    window.sessionStorage.removeItem(localKey(null));
  } catch {
    /* ignore */
  }
}

export interface SyncResult {
  records: UserDocumentRecord[];
  syncError: string | null;
}

/**
 * Load all saved document records for the signed-in user from Firestore
 * (users/{uid}/documents), pushing any previously unsynced local records and
 * falling back to localStorage with a visible syncError when Firestore fails.
 */
export async function fetchUserRecords(uid: string | null): Promise<UserDocumentRecord[]> {
  const result = await fetchUserRecordsWithStatus(uid);
  return result.records;
}

export async function fetchUserRecordsWithStatus(uid: string | null): Promise<SyncResult> {
  const db = getFirebaseDb();
  if (uid && db) {
    try {
      const colRef = collection(db, "users", uid, "documents");
      const q = query(colRef, orderBy("updatedAt", "desc"));
      const snap = await getDocs(q);
      const remote = snap.docs.map((d) => d.data() as UserDocumentRecord);
      const remoteById = new Map(remote.map((r) => [r.workspaceId, r]));

      // Push any records created while Firestore was unreachable/blocked, or legacy
      // local records on first-ever successful cloud sync when Firestore is empty.
      const unsyncedIds = readUnsyncedIds(uid);
      const local = readLocalRecords(uid);
      const migrateLegacyLocal = remote.length === 0 && local.length > 0 && !hasSyncedOnce(uid);
      const toPush = local.filter((r) => {
        const saved = remoteById.get(r.workspaceId);
        return (unsyncedIds.has(r.workspaceId) || migrateLegacyLocal) &&
          (!saved || r.updatedAt > saved.updatedAt);
      });
      let syncError: string | null = null;
      for (const rec of toPush) {
        try {
          await setDoc(doc(db, "users", uid, "documents", rec.workspaceId), rec, { merge: true });
          clearUnsynced(uid, rec.workspaceId);
        } catch (error) {
          syncError = formatSyncError(error);
        } finally {
          remoteById.set(rec.workspaceId, rec);
        }
      }
      markSyncedOnce(uid);

      const sorted = [...remoteById.values()].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
      writeLocalRecords(uid, sorted);
      return { records: sorted, syncError };
    } catch (err) {
      return { records: readLocalRecords(uid), syncError: formatSyncError(err) };
    }
  }
  return { records: readLocalRecords(uid), syncError: null };
}

/** Save or update a workspace document record in Firestore and localStorage. */
export async function upsertUserRecord(
  uid: string | null,
  record: UserDocumentRecord,
): Promise<UserDocumentRecord[]> {
  const result = await upsertUserRecordWithStatus(uid, record);
  return result.records;
}

export async function upsertUserRecordWithStatus(
  uid: string | null,
  record: UserDocumentRecord,
): Promise<SyncResult> {
  const all = readLocalRecords(uid);
  const prev = all.find((r) => r.workspaceId === record.workspaceId);
  const merged: UserDocumentRecord = prev
    ? {
        ...prev,
        ...record,
        accountantToken: record.accountantToken ?? prev.accountantToken,
        clientToken: record.clientToken ?? prev.clientToken,
        status:
          record.status === "approved" || prev.status === "approved" ? "approved" : "draft",
        createdAt: prev.createdAt || record.createdAt,
        source: prev.source || record.source,
      }
    : record;

  const existing = all.filter((r) => r.workspaceId !== record.workspaceId);
  const next = [merged, ...existing].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
  writeLocalRecords(uid, next);

  const db = getFirebaseDb();
  if (uid && db) {
    try {
      const docRef = doc(db, "users", uid, "documents", record.workspaceId);
      await setDoc(docRef, merged, { merge: true });
      clearUnsynced(uid, record.workspaceId);
      return { records: next, syncError: null };
    } catch (err) {
      markUnsynced(uid, record.workspaceId);
      return { records: next, syncError: formatSyncError(err) };
    }
  }
  return { records: next, syncError: null };
}

/** Update approval status and client token on a saved record. */
export async function markUserRecordApproved(
  uid: string | null,
  workspaceId: string,
  clientToken: string | null,
  fallback?: Partial<UserDocumentRecord>,
): Promise<UserDocumentRecord[]> {
  const result = await markUserRecordApprovedWithStatus(uid, workspaceId, clientToken, fallback);
  return result.records;
}

export async function markUserRecordApprovedWithStatus(
  uid: string | null,
  workspaceId: string,
  clientToken: string | null,
  fallback?: Partial<UserDocumentRecord>,
): Promise<SyncResult> {
  const now = new Date().toISOString();
  const current = readLocalRecords(uid);
  const found = current.some((r) => r.workspaceId === workspaceId);
  const next = found
    ? current.map((r) =>
        r.workspaceId === workspaceId
          ? { ...r, status: "approved" as const, clientToken, updatedAt: now }
          : r,
      )
    : [
        {
          workspaceId,
          businessName: fallback?.businessName ?? "Workspace",
          periodLabel: fallback?.periodLabel ?? "Current period",
          status: "approved" as const,
          accountantToken: fallback?.accountantToken ?? null,
          clientToken,
          findingsCount: fallback?.findingsCount ?? 0,
          highFindingsCount: fallback?.highFindingsCount ?? 0,
          headlineMetricLabel: fallback?.headlineMetricLabel ?? "Headline",
          headlineMetricValue: fallback?.headlineMetricValue ?? "—",
          source: fallback?.source ?? "upload",
          createdAt: fallback?.createdAt ?? now,
          updatedAt: now,
        },
        ...current,
      ];
  writeLocalRecords(uid, next);

  const db = getFirebaseDb();
  if (uid && db) {
    try {
      const docRef = doc(db, "users", uid, "documents", workspaceId);
      await setDoc(
        docRef,
        {
          ...(found ? {} : next[0]),
          status: "approved",
          clientToken,
          updatedAt: now,
        },
        { merge: true },
      );
      clearUnsynced(uid, workspaceId);
      return { records: next, syncError: null };
    } catch (err) {
      markUnsynced(uid, workspaceId);
      return { records: next, syncError: formatSyncError(err) };
    }
  }
  return { records: next, syncError: null };
}

/** Clear approval status and client token when an approved claim is edited. */
export async function clearUserRecordApproval(
  uid: string | null,
  workspaceId: string,
): Promise<UserDocumentRecord[]> {
  const now = new Date().toISOString();
  const current = readLocalRecords(uid);
  const next = current.map((r) =>
    r.workspaceId === workspaceId
      ? { ...r, status: "draft" as const, clientToken: null, updatedAt: now }
      : r,
  );
  writeLocalRecords(uid, next);

  const db = getFirebaseDb();
  if (uid && db) {
    try {
      const docRef = doc(db, "users", uid, "documents", workspaceId);
      await setDoc(
        docRef,
        {
          status: "draft",
          clientToken: null,
          updatedAt: now,
        },
        { merge: true },
      );
    } catch {
      markUnsynced(uid, workspaceId);
    }
  }
  return next;
}

/** Delete a saved document record from Firestore and localStorage. */
export async function deleteUserRecord(
  uid: string | null,
  workspaceId: string,
): Promise<UserDocumentRecord[]> {
  const next = readLocalRecords(uid).filter((r) => r.workspaceId !== workspaceId);
  writeLocalRecords(uid, next);
  if (uid) clearUnsynced(uid, workspaceId);

  const db = getFirebaseDb();
  if (uid && db) {
    try {
      const docRef = doc(db, "users", uid, "documents", workspaceId);
      await deleteDoc(docRef);
    } catch {
      /* ignore */
    }
  }
  return next;
}
