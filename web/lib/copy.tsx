"use client";

import { createContext, useContext, useEffect, useState, useSyncExternalStore, type ReactNode } from "react";

import { getCopy, type Copy } from "./api";

/**
 * Product copy loaded once from GET /api/copy. The web app references keys only —
 * it holds no inline product strings (docs/UI_SPEC.md section 10). Components read
 * copy through `useCopy`; nothing product-facing renders until it has loaded.
 */

interface CopyContextValue {
  copy: Copy | null;
  error: boolean;
}

const CopyContext = createContext<CopyContextValue>({ copy: null, error: false });

export function CopyProvider({ children }: { children: ReactNode }) {
  const [copy, setCopy] = useState<Copy | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getCopy()
      .then((loaded) => {
        if (!cancelled) setCopy(loaded);
      })
      .catch(() => {
        if (!cancelled) setError(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (error) {
    return (
      <main role="alert" className="mx-auto max-w-lg p-8">
        <p>Couldn’t connect to the report service. Check your connection and try again.</p>
        <button type="button" className="mt-4 underline" onClick={() => window.location.reload()}>Retry</button>
      </main>
    );
  }

  return <CopyContext.Provider value={{ copy, error }}>{children}</CopyContext.Provider>;
}

function lookup(copy: Copy | null, path: string): unknown {
  if (!copy) return undefined;
  let node: unknown = copy;
  for (const part of path.split(".")) {
    if (node && typeof node === "object" && part in (node as Record<string, unknown>)) {
      node = (node as Record<string, unknown>)[part];
    } else {
      return undefined;
    }
  }
  return node;
}

function interpolate(template: string, vars?: Record<string, string | number>): string {
  if (!vars) return template;
  return template.replace(/\{(\w+)\}/g, (match, key: string) =>
    key in vars ? String(vars[key]) : match,
  );
}

export interface CopyApi {
  /** Resolve a dotted key to a string, interpolating `{var}` placeholders. */
  t: (path: string, vars?: Record<string, string | number>) => string;
  /** Resolve a dotted key to an arbitrary value (lists, nested objects). */
  raw: (path: string) => unknown;
  loaded: boolean;
  error: boolean;
}

const subscribe = () => () => {};

export function useCopy(): CopyApi {
  const { copy: current, error } = useContext(CopyContext);
  // A route may hydrate after the provider has already fetched the copy.
  const copy = useSyncExternalStore(subscribe, () => current, () => null);
  return {
    t: (path, vars) => {
      const value = lookup(copy, path);
      return typeof value === "string" ? interpolate(value, vars) : path;
    },
    raw: (path) => lookup(copy, path),
    loaded: copy !== null,
    error,
  };
}
