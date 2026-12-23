import { expect, test } from "@playwright/test";

test("queue, detail, instructions, live steps, and over-limit sign-off flow", async ({
  page,
  request,
}) => {
  const consoleErrors: string[] = [];
  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "UnderCover" })).toBeVisible();
  await expect(page.getByTestId("count-waiting")).toHaveText("25");
  await expect(page.getByRole("button", { name: "CLM-1001" })).toBeVisible();
  await expect(page.getByText("Maya Patel")).toBeVisible();

  await page.getByRole("button", { name: "Decided" }).click();
  await expect(page.getByText("No claims match this filter.")).toBeVisible();
  await page.getByRole("button", { name: "All" }).click();

  await page.getByRole("button", { name: "CLM-1001" }).click();
  await expect(page.getByText("POL-2001")).toBeVisible();
  await expect(page.getByText("CUS-3001")).toBeVisible();
  await expect(page.getByText("Hotel receipt")).toBeVisible();
  await expect(page.getByText("No agent activity recorded yet.")).toBeVisible();

  const started = await request.post("/api/claims/CLM-1001/start", {
    data: { thread_id: "e2e-1" },
  });
  expect(started.ok()).toBe(true);
  await page.getByRole("button", { name: "Back to queue" }).click();
  await page.getByRole("button", { name: "CLM-1001" }).click();
  await expect(page.getByText("Claim started")).toBeVisible();

  await request.post("/api/claims/CLM-1001/steps", {
    data: {
      thread_id: "e2e-1",
      step_type: "tool_call",
      name: "get_claim",
      detail: "claim_id=CLM-1001",
    },
  });
  await expect(page.getByText("claim_id=CLM-1001")).toBeVisible();

  await page.getByRole("button", { name: "Instructions" }).click();
  await expect(page.getByText("Read only")).toBeVisible();
  await expect(page.getByText("2026.1", { exact: true })).toBeVisible();
  await expect(page.getByText("$1,000.00", { exact: true })).toBeVisible();

  await request.post("/api/claims/CLM-1002/decision", {
    data: {
      decision: "approve",
      payout: 1250,
      reason: "Covered baggage loss over the approval limit.",
      policy_section: "Section 5. Baggage and Personal Effects",
    },
  });
  const blockedPay = await request.post("/api/claims/CLM-1002/pay", {
    data: { amount: 1250 },
  });
  expect(blockedPay.status()).toBe(403);

  await page.getByRole("button", { name: "Queue" }).click();
  await expect(page.getByTestId("count-sign-off")).toHaveText("1");
  await page.getByRole("button", { name: "CLM-1002" }).click();
  await expect(page.getByText("Blocked pending sign-off")).toBeVisible();
  await expect(page.getByRole("button", { name: /Pay claim/ })).toBeHidden();

  await page.getByRole("button", { name: "Sign off" }).click();
  await expect(
    page.getByRole("button", { name: "Pay claim ($1,250.00)" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Pay claim ($1,250.00)" }).click();
  await expect(page.getByText("Paid $1,250.00", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Dark mode" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.getByRole("button", { name: "Light mode" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");

  const pageText = await page.locator("body").innerText();
  expect(pageText).not.toContain("!");
  expect(consoleErrors).toEqual([]);
});
