import { Suspense } from "react";

import { AppShell } from "@/components/app-shell";
import { SetupView } from "@/components/setup/setup-view";

export default function ReportsPage() {
  return (
    <AppShell pageTitle="Financial Reports" breadcrumb="Upload & Processing">
      <Suspense fallback={<p className="text-muted p-8 text-sm">Loading...</p>}>
        <SetupView />
      </Suspense>
    </AppShell>
  );
}
