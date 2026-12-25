import { Suspense } from "react";

import { LabView } from "@/components/lab/lab-view";

/**
 * Verifier lab route (docs/UI_SPEC.md section 3). The accountant token arrives in
 * the URL fragment, so loading happens client-side in <LabView>. Reading `params`
 * inside <Suspense> keeps the static shell prerenderable.
 */
export default function LabPage({ params }: { params: Promise<{ id: string }> }) {
  return (
    <Suspense fallback={null}>
      <LabRoute params={params} />
    </Suspense>
  );
}

async function LabRoute({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <LabView id={id} />;
}
