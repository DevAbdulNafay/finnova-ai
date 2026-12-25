import { Suspense } from "react";

import { ReviewView } from "@/components/review/review-view";

/**
 * Accountant Review route (docs/UI_SPEC.md section 3). The token arrives in the
 * URL fragment, which the server never sees, so all data loading happens in the
 * client <ReviewView>. `params` is dynamic (Next's App Router gives it as a
 * Promise); reading it inside <Suspense> lets the static shell prerender while
 * the id-dependent part stays dynamic (Cache Components / partial prerendering).
 */
export default function ReviewPage({ params }: { params: Promise<{ id: string }> }) {
  return (
    <Suspense fallback={null}>
      <ReviewRoute params={params} />
    </Suspense>
  );
}

async function ReviewRoute({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ReviewView id={id} />;
}
