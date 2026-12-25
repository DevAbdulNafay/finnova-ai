import { Suspense } from "react";

import { ClientView } from "@/components/client/client-view";

/**
 * Client view route (docs/UI_SPEC.md section 3). The client token arrives in the
 * URL fragment, which the server never sees, so all data loading happens in the
 * client <ClientView>. Reading `params` inside <Suspense> lets the static shell
 * prerender while the id-dependent part stays dynamic.
 */
export default function ClientPage({ params }: { params: Promise<{ id: string }> }) {
  return (
    <Suspense fallback={null}>
      <ClientRoute params={params} />
    </Suspense>
  );
}

async function ClientRoute({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ClientView id={id} />;
}
