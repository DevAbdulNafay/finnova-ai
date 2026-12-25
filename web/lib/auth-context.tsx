"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import {
  createUserWithEmailAndPassword,
  GoogleAuthProvider,
  onAuthStateChanged,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut as firebaseSignOut,
  updateProfile,
  type User,
} from "firebase/auth";

import { getFirebaseAuth, isFirebaseConfigured } from "./firebase";
import {
  clearGuestRecords,
  clearUserRecordApproval,
  deleteUserRecord,
  fetchUserRecords,
  fetchUserRecordsWithStatus,
  markUserRecordApprovedWithStatus,
  upsertUserRecordWithStatus,
  type UserDocumentRecord,
} from "./records";
import { clearAllAccountantTokens, getToken } from "./token";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  isConfigured: boolean;
  records: UserDocumentRecord[];
  recordsLoading: boolean;
  syncError: string | null;
  signInWithEmail: (email: string, password: string) => Promise<void>;
  signUpWithEmail: (email: string, password: string, displayName: string) => Promise<void>;
  signInWithGoogle: () => Promise<void>;
  signOut: () => Promise<void>;
  saveDocumentRecord: (record: UserDocumentRecord) => Promise<void>;
  markDocumentApproved: (
    workspaceId: string,
    clientToken: string | null,
    fallback?: Partial<UserDocumentRecord>,
  ) => Promise<void>;
  clearDocumentApproval: (workspaceId: string) => Promise<void>;
  removeDocumentRecord: (workspaceId: string) => Promise<void>;
  refreshRecords: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loading: false,
  isConfigured: false,
  records: [],
  recordsLoading: false,
  syncError: null,
  signInWithEmail: async () => {},
  signUpWithEmail: async () => {},
  signInWithGoogle: async () => {},
  signOut: async () => {},
  saveDocumentRecord: async () => {},
  markDocumentApproved: async () => {},
  clearDocumentApproval: async () => {},
  removeDocumentRecord: async () => {},
  refreshRecords: async () => {},
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(isFirebaseConfigured);
  const [records, setRecords] = useState<UserDocumentRecord[]>([]);
  const [recordsLoading, setRecordsLoading] = useState<boolean>(false);
  const [syncError, setSyncError] = useState<string | null>(null);
  const loadSeqRef = useRef(0);

  const loadRecords = useCallback(async (uid: string | null) => {
    const seq = ++loadSeqRef.current;
    setRecordsLoading(true);
    try {
      const res = await fetchUserRecordsWithStatus(uid);
      if (seq === loadSeqRef.current) {
        setRecords(res.records);
        setSyncError(res.syncError);
      }
    } finally {
      if (seq === loadSeqRef.current) {
        setRecordsLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const auth = getFirebaseAuth();
    if (!auth) {
      if (!isFirebaseConfigured) {
        void fetchUserRecords(null).then(setRecords);
      } else {
        clearGuestRecords();
      }
      return;
    }
    let signedIn: string | null = null;
    const unsub = onAuthStateChanged(auth, (nextUser) => {
      setUser(nextUser);
      setLoading(false);
      if (nextUser || signedIn) {
        clearGuestRecords();
        if (signedIn && signedIn !== nextUser?.uid) clearAllAccountantTokens();
      }
      signedIn = nextUser?.uid ?? null;
      setRecords([]);
      setSyncError(null);
      void loadRecords(signedIn);
    });
    return () => unsub();
  }, [loadRecords]);

  const signInWithEmail = useCallback(async (email: string, password: string) => {
    const auth = getFirebaseAuth();
    if (!auth) throw new Error("Firebase is not configured.");
    await signInWithEmailAndPassword(auth, email, password);
  }, []);

  const signUpWithEmail = useCallback(
    async (email: string, password: string, displayName: string) => {
      const auth = getFirebaseAuth();
      if (!auth) throw new Error("Firebase is not configured.");
      const cred = await createUserWithEmailAndPassword(auth, email, password);
      if (displayName.trim()) {
        await updateProfile(cred.user, { displayName: displayName.trim() });
      }
    },
    [],
  );

  const signInWithGoogle = useCallback(async () => {
    const auth = getFirebaseAuth();
    if (!auth) throw new Error("Firebase is not configured.");
    const provider = new GoogleAuthProvider();
    await signInWithPopup(auth, provider);
  }, []);

  const signOut = useCallback(async () => {
    const auth = getFirebaseAuth();
    ++loadSeqRef.current;
    setUser(null);
    setRecords([]);
    setSyncError(null);
    setRecordsLoading(false);
    clearGuestRecords();
    clearAllAccountantTokens();
    if (!auth) return;
    await firebaseSignOut(auth);
  }, []);

  const saveDocumentRecord = useCallback(
    async (record: UserDocumentRecord) => {
      if (isFirebaseConfigured && !user && !getToken(record.workspaceId)) return;
      const seq = ++loadSeqRef.current;
      setRecordsLoading(false);
      setRecords((prev) => {
        const existing = prev.find((r) => r.workspaceId === record.workspaceId);
        const merged: UserDocumentRecord = existing
          ? {
              ...existing,
              ...record,
              accountantToken: record.accountantToken ?? existing.accountantToken,
              clientToken: record.clientToken ?? existing.clientToken,
              status:
                record.status === "approved" || existing.status === "approved"
                  ? "approved"
                  : "draft",
              createdAt: existing.createdAt || record.createdAt,
              source: existing.source || record.source,
            }
          : record;
        return [merged, ...prev.filter((r) => r.workspaceId !== record.workspaceId)].sort((a, b) =>
          b.updatedAt.localeCompare(a.updatedAt),
        );
      });
      const res = await upsertUserRecordWithStatus(user?.uid ?? null, record);
      if (seq !== loadSeqRef.current) return;
      setRecords(res.records);
      setSyncError(res.syncError);
    },
    [user],
  );

  const markDocumentApproved = useCallback(
    async (
      workspaceId: string,
      clientToken: string | null,
      fallback?: Partial<UserDocumentRecord>,
    ) => {
      if (isFirebaseConfigured && !user && !getToken(workspaceId)) return;
      const seq = ++loadSeqRef.current;
      setRecordsLoading(false);
      const now = new Date().toISOString();
      setRecords((prev) => {
        const found = prev.some((r) => r.workspaceId === workspaceId);
        if (found) {
          return prev.map((r) =>
            r.workspaceId === workspaceId
              ? { ...r, status: "approved" as const, clientToken, updatedAt: now }
              : r,
          );
        }
        return [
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
          ...prev,
        ];
      });
      const res = await markUserRecordApprovedWithStatus(
        user?.uid ?? null,
        workspaceId,
        clientToken,
        fallback,
      );
      if (seq !== loadSeqRef.current) return;
      setRecords(res.records);
      setSyncError(res.syncError);
    },
    [user],
  );

  const clearDocumentApproval = useCallback(
    async (workspaceId: string) => {
      if (isFirebaseConfigured && !user && !getToken(workspaceId)) return;
      const seq = ++loadSeqRef.current;
      setRecordsLoading(false);
      const now = new Date().toISOString();
      setRecords((prev) =>
        prev.map((r) =>
          r.workspaceId === workspaceId
            ? { ...r, status: "draft" as const, clientToken: null, updatedAt: now }
            : r,
        ),
      );
      const next = await clearUserRecordApproval(user?.uid ?? null, workspaceId);
      if (seq === loadSeqRef.current) setRecords(next);
    },
    [user],
  );

  const removeDocumentRecord = useCallback(
    async (workspaceId: string) => {
      const seq = ++loadSeqRef.current;
      setRecordsLoading(false);
      setRecords((prev) => prev.filter((r) => r.workspaceId !== workspaceId));
      const next = await deleteUserRecord(user?.uid ?? null, workspaceId);
      if (seq === loadSeqRef.current) setRecords(next);
    },
    [user],
  );

  const refreshRecords = useCallback(async () => {
    await loadRecords(user?.uid ?? null);
  }, [loadRecords, user]);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        isConfigured: isFirebaseConfigured,
        records,
        recordsLoading,
        syncError,
        signInWithEmail,
        signUpWithEmail,
        signInWithGoogle,
        signOut,
        saveDocumentRecord,
        markDocumentApproved,
        clearDocumentApproval,
        removeDocumentRecord,
        refreshRecords,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  return useContext(AuthContext);
}
