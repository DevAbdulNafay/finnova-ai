import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SourceChip } from "@/components/review/source-chip";
import type { MetricView } from "@/lib/api";

const metric: MetricView = {
  key: "M32",
  label: "Rent as a share of sales",
  period_label: "last 3 months",
  display: "22%",
};

describe("SourceChip", () => {
  it("renders a focusable figure chip with a tooltip from the metric", () => {
    render(<SourceChip text="22%" metric={metric} />);
    const chip = screen.getByText("22%");

    expect(chip).toHaveClass("fig");
    // Keyboard focus must reach the chip (the CSS tooltip opens on focus).
    expect(chip).toHaveAttribute("tabindex", "0");
    // The tooltip names the metric label, period and key (no figure is formatted here).
    expect(chip).toHaveAttribute(
      "data-tip",
      "Rent as a share of sales, last 3 months, M32",
    );
  });

  it("renders without a tooltip when the metric is unknown", () => {
    render(<SourceChip text="22%" metric={undefined} />);
    const chip = screen.getByText("22%");
    expect(chip).toHaveClass("fig");
    expect(chip).not.toHaveAttribute("data-tip");
  });
});
