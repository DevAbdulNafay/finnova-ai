"use client";

import { useSyncExternalStore } from "react";
import { ClientView } from "@/components/client/client-view";
import { LabView } from "@/components/lab/lab-view";
import { ReviewView } from "@/components/review/review-view";

const subscribe = () => () => {};

/** Hosting serves one static HTML shell for each private route. No record or
 * token is needed at build time. Resolve the actual ID only after hydration. */
export default function FirebaseRoute() {
  const path = useSyncExternalStore(subscribe, () => window.location.pathname, () => "");
  if (!path) return null;
  const match = /^\/(?:c\/([\da-f]{32})|w\/([\da-f]{32})\/(review|lab))\/?$/i.exec(path);
  if (!match) return <main className="p-8">Invalid report link.</main>;
  if (match[1]) return <ClientView id={match[1]} />;
  return match[3] === "review" ? <ReviewView id={match[2]} /> : <LabView id={match[2]} />;
}
