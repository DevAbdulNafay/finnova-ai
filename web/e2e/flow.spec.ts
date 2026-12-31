import { expect, test } from "@playwright/test";

/**
 * The full trust flow (docs/UI_SPEC.md check 7), end to end against the real API
 * in FIXTURE_MODE: load a demo, generate, see an edit to a wrong value blocked at
 * approval, approve, open the client link, and see a tax question refused.
 */
test("demo → generate → edit blocked → approve → client unlocks → chat refusal", async ({
  page,
}) => {
  await page.goto("/reports");

  // Pick a demo business and generate.
  await page.getByRole("button").filter({ hasText: "Greenleaf" }).first().click();
  await page.getByRole("button", { name: "Generate memo" }).click();

  const openMemo = page.getByRole("link", { name: "Open the memo" });
  await expect(openMemo).toBeVisible({ timeout: 30_000 });
  await openMemo.click();
  await expect(page).toHaveURL(/\/w\/.+\/review/);

  // Edit the first claim to a figure that exists nowhere: approval must block.
  await page.getByRole("button", { name: "Edit" }).first().click();
  await page.getByRole("textbox", { name: "Edit", exact: true }).fill("The total came to $123456789 for the period under review.");
  await page.getByRole("button", { name: "Save", exact: true }).click();

  const approveButton = page.getByRole("button", { name: "Approve and release to client" });
  await expect(approveButton).toBeDisabled();
  await expect(page.getByText("Resolve or confirm every flagged figure before approving.")).toBeVisible();

  // The bad edit was never saved (the API returned 422); reload to a clean memo.
  await page.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(page.getByText("Resolve or confirm every flagged figure before approving.")).toHaveCount(0);
  await page.reload();

  await page.getByLabel("Your name").fill("Pat, CPA");
  await page.getByLabel("I have reviewed the figures and the wording").check();
  await page.getByRole("button", { name: "Approve and release to client" }).click();

  // The client link appears; open it.
  const linkInput = page.locator("input[readonly]").last();
  await expect(linkInput).toBeVisible({ timeout: 15_000 });
  const reviewPath = new URL(page.url()).pathname;
  const clientUrl = await linkInput.inputValue();
  expect(clientUrl).toContain("/c/");
  await page.goto("/chat");
  const question = page.getByPlaceholder("Ask about your numbers");
  await question.fill("let me know exactly what is this ?");
  await question.press("Enter");
  await expect(page.getByText(/This is the financial memo your accountant approved/)).toBeVisible();
  await question.fill("How much cash do I have?");
  await question.press("Enter");
  await expect(page.getByTestId("answer-answered").last().locator(".fig").first()).toBeVisible();
  await expect(page.getByText("18 questions left in this workspace")).toBeVisible();
  await page.reload();
  await expect(page.getByTestId("answer-answered")).toHaveCount(2);
  await page.goto(clientUrl);

  // The client memo is unlocked (its title renders).
  await expect(page.getByRole("heading", { name: /What this means for/ })).toBeVisible();

  // A tax question is refused with the neutral refusal style.
  await page.getByPlaceholder("Ask about your numbers").fill("Can I deduct my car for tax?");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await expect(page.getByTestId("answer-blocked")).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("17 questions left in this workspace")).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download memo (HTML)" }).click();
  expect(await (await download).failure()).toBeNull();

  // A later edit invalidates the issued link. The older chat cannot be reused.
  await page.goto(reviewPath);
  await page.getByRole("button", { name: "Edit", exact: true }).first().click();
  const editor = page.getByLabel("Edit", { exact: true });
  await editor.fill((await editor.inputValue()) + " Please review this with your accountant.");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByLabel("Your name")).toBeVisible();
  await page.goto("/chat");
  await expect(page.getByText("Approve a memo to unlock AI Chat")).toBeVisible();
  await page.goto(clientUrl);
  await expect(page.getByRole("heading", { name: "Not ready yet" })).toBeVisible();
  await expect(page.getByPlaceholder("Ask about your numbers")).toHaveCount(0);
});

for (const format of ["CSV", "Excel"]) {
  test(`upload ${format}, validate, open report and delete it`, async ({ page }) => {
    await page.goto("/reports");
    await page.getByRole("tab", { name: "Upload files" }).click();
    const root = "../data/synthetic/greenleaf_grocer/";
    await page.getByLabel("Business name").fill("Demo Bakery");
    const generate = page.getByRole("button", { name: "Generate memo" });
    await expect(generate).toBeDisabled();
    if (format === "CSV") {
      await page.getByLabel("P&L (.csv)").setInputFiles(root + "pnl.csv");
      await page.getByLabel("Balance Sheet (.csv)").setInputFiles(root + "balance_sheet.csv");
    } else {
      await page.getByLabel("Workbook (.xlsx)").setInputFiles(root + "greenleaf_grocer.xlsx");
    }
    await expect(generate).toBeEnabled();
    await generate.click();
    await page.getByRole("link", { name: "Open the memo" }).click();
    await expect(page.getByLabel("Your name")).toBeVisible();
    page.once("dialog", (dialog) => dialog.accept());
    const deleted = page.waitForResponse((r) => r.request().method() === "DELETE");
    await page.getByTitle("Delete workspace").first().click();
    expect((await deleted).status()).toBe(204);
    await page.waitForURL("/");
    await page.goto("/documents");
    await expect(page.getByText("Demo Bakery")).toHaveCount(0);
  });
}

test("explains a hosting upload limit and allows a smaller retry", async ({ page }) => {
  await page.goto("/reports");
  await page.getByRole("tab", { name: "Upload files" }).click();
  await page.getByLabel("Business name").fill("Demo Bakery");
  const file = page.getByLabel("Workbook (.xlsx)");
  await page.route("**/api/validate", (route) => route.fulfill({ status: 413 }), { times: 1 });
  await file.setInputFiles({ name: "large.xlsx", mimeType: "application/octet-stream", buffer: Buffer.from("demo") });
  await expect(page.getByText(/The upload is too large/)).toBeVisible();
  const generate = page.getByRole("button", { name: "Generate memo" });
  await expect(generate).toBeDisabled();
  await file.setInputFiles("../data/synthetic/greenleaf_grocer/greenleaf_grocer.xlsx");
  await expect(generate).toBeEnabled();
  await expect(page.getByText(/The upload is too large/)).toHaveCount(0);
});

test("dashboard routes render on a phone", async ({ page }) => {
  test.setTimeout(210_000);
  await page.setViewportSize({ width: 390, height: 844 });
  const errors: string[] = [];
  page.on("pageerror", (err) => errors.push(err.name));
  for (const route of ["/", "/analytics", "/approvals", "/chat", "/clients", "/documents",
    "/how-it-works", "/insights", "/memo", "/portal", "/reports", "/settings", "/verification"]) {
    expect((await page.goto(route))?.ok(), route).toBeTruthy();
    await expect(page.getByRole("heading").first(), route).toBeVisible();
    await expect(page.getByText(/Application error/)).toHaveCount(0);
  }
  expect(errors).toEqual([]);
});
