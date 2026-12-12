import { expect, test, type Page } from "@playwright/test";
import { PASSWORD } from "../playwright.config";

async function signIn(page: Page, email: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Today" })).toBeVisible();
}

test("manager: plan, approve a held order, search, count stock", async ({ page }) => {
  await signIn(page, "manager@demo-bistro.test");
  await expect(page.getByText("Check the invoice: order #1")).toBeVisible();
  if (process.env.SCREENSHOTS) await page.screenshot({ path: "../../docs/screenshots/today.png" });

  // The 07:00 planning, run by hand: one order is held because the oil price rose too much.
  await page.getByRole("button", { name: "Run planning" }).click();
  await expect(page.getByText("Planning finished")).toBeVisible({ timeout: 30_000 });
  await page.getByRole("link", { name: "Orders", exact: true }).click();
  await page.getByRole("button", { name: "Needs approval" }).click();
  await page.getByRole("row", { name: /#2 Merkato Wholesale/ }).click();
  await expect(page.getByText(/above the 5% limit/).first()).toBeVisible();
  if (process.env.SCREENSHOTS) await page.screenshot({ path: "../../docs/screenshots/held-order.png" });
  await page.getByRole("button", { name: /Confirm and send order #2/ }).click();
  await expect(page.getByText("Order #2 approved")).toBeVisible();

  // Ctrl+K finds orders and suppliers.
  await page.keyboard.press("Control+k");
  await page.getByRole("textbox", { name: "Search" }).fill("merk");
  await expect(page.getByRole("option", { name: /Order #1 · Merkato Wholesale/ })).toBeVisible();
  await page.keyboard.press("Escape");

  // A stock count below the ledger shows the gap in birr.
  await page.goto("/stock");
  await page.getByRole("combobox").selectOption({ label: "Chicken" });
  await page.getByPlaceholder("How much is there?").fill("1");
  await page.getByRole("button", { name: "Save count" }).click();
  await expect(page.getByText(/below expected/)).toBeVisible();
});

test("kitchen staff can count but not approve or change rules", async ({ page }) => {
  await signIn(page, "kitchen@demo-bistro.test");
  await expect(page.getByRole("link", { name: "Rules & settings" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Run planning" })).toHaveCount(0);
  await page.goto("/stock");
  await expect(page.getByRole("button", { name: "Save count" })).toBeVisible();
});
