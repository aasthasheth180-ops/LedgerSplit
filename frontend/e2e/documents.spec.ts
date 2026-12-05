import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { test, expect, type Page } from "@playwright/test";

const sameOrigin = process.env.TEST_BROWSER_BASE_URL;
const base = sameOrigin ?? "http://localhost:8080";
const api = sameOrigin ? base + "/api" : "http://127.0.0.1:18082";
const password = "SyntheticDocumentBrowser42!";

test.skip(process.env.TEST_PHASE7_BROWSER !== "1", "Requires the isolated Phase 7 browser backend");
test.use({ trace: "off", screenshot: "off" });

function image(lines: string[]) {
  return execFileSync(process.env.TEST_BROWSER_PYTHON ?? "../.venv/Scripts/python.exe", [
    "-c", [
      "import sys",
      "from PIL import Image, ImageDraw, ImageFont",
      "image = Image.new('RGB', (800, 420), 'white')",
      "drawing = ImageDraw.Draw(image)",
      "font = ImageFont.load_default(size=35)",
      "for index, line in enumerate(sys.argv[1:]):",
      "    drawing.text((40, 30 + 49 * index), line, fill='black', font=font)",
      "image.save(sys.stdout.buffer, format='PNG')",
    ].join("\n"),
    ...lines,
  ]);
}

async function login(page: Page, email: string) {
  page.setDefaultTimeout(15_000);
  if (!sameOrigin) {
    await page.route("**/api/**", async (route) => {
      const url = new URL(route.request().url());
      const response = await route.fetch({ url: api + url.pathname.slice(4) + url.search });
      await route.fulfill({ response });
    });
  }
  await page.goto("/login", { waitUntil: "domcontentloaded" });
  await page.getByPlaceholder("you@example.com").fill(email);
  await page.getByPlaceholder("Enter your password", { exact: true }).fill(password);
  const loginResponse = page.waitForResponse((r) => r.url().endsWith("/api/auth/login"));
  await page.locator('button[type="submit"]').click();
  const response = await loginResponse;
  expect(response.status()).toBe(200);
  await expect(page).toHaveURL(/\/expenses$/);
  return { Authorization: "Bearer " + (await response.json()).access_token };
}

test("review a receipt and settle screenshot evidence across desktop and mobile", async ({ browser, request }) => {
  test.setTimeout(150_000);
  const suffix = randomUUID();
  const aliceEmail = "receipt-" + suffix + "@example.com";
  const bobEmail = "evidence-" + suffix + "@example.com";
  for (const [email, name] of [[aliceEmail, "Alice Browser"], [bobEmail, "Bob Browser"]]) {
    const result = await request.post(api + "/auth/register", {
      headers: { Origin: base }, data: { email, full_name: name, password },
    });
    expect(result.status()).toBe(201);
  }
  const desktop = await browser.newContext({ baseURL: base, viewport: { width: 1440, height: 900 } });
  const mobile = await browser.newContext({ baseURL: base, viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  try {
    const alice = await desktop.newPage();
    const bob = await mobile.newPage();
    const aliceAuth = await login(alice, aliceEmail);
    const bobAuth = await login(bob, bobEmail);
    const created = await request.post(api + "/groups", {
      headers: aliceAuth, data: { name: "Synthetic browser " + suffix, member_emails: [bobEmail] },
    });
    expect(created.status()).toBe(201);
    const group = (await created.json()).id;
    const groupApi = api + "/groups/" + group;
    const selectGroup = async (page: Page) => {
      if (!page.url().endsWith("/financial-documents")) {
        const navigate = page.getByRole("button", { name: "Open navigation" });
        if (await navigate.isVisible()) await navigate.click();
        await page.getByRole("link", { name: /Receipts and evidence/ }).click();
        await expect(page).toHaveURL(/\/financial-documents$/);
      }
      await page.getByRole("combobox", { name: "Group", exact: true }).selectOption(String(group));
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    };
    const paymentScreen = async (page: Page) => {
      await selectGroup(page);
      await page.getByLabel("Document type").selectOption("payment");
      const loaded = page.waitForResponse((r) => r.url().includes('/payment-requests') && r.request().method() === 'GET');
      await page.getByRole("button", { name: "Load payment requests and reports" }).click();
      expect((await loaded).status()).toBe(200);
    };
    const balances = async () => {
      const reply = await request.get(groupApi + "/balances", { headers: aliceAuth });
      expect(reply.status()).toBe(200);
      return (await reply.json()).balances.map((row: {net_balance: string}) => row.net_balance);
    };

    await selectGroup(alice);
    await alice.getByLabel("PNG or JPEG image").setInputFiles({
      name: "synthetic-receipt.png", mimeType: "image/png",
      buffer: image(["SYNTHETIC MARKET", "10 x BREAD @ 1.00 10.00", "SUBTOTAL USD 10.00", "TOTAL USD 10.01"]),
    });
    await alice.getByRole("button", { name: "Scan Receipt" }).click();
    await expect(alice.getByText("Reading image...", { exact: true })).toBeVisible();
    await expect(alice.getByRole("heading", { name: "Review receipt" })).toBeVisible();
    await expect(alice.getByLabel(/^Total/)).toHaveValue("10.01");
    await alice.getByLabel(/^Merchant/).fill("Corrected browser receipt");
    await alice.getByLabel(/^Subtotal/).fill("10.00");
    await alice.getByLabel(/^Tax/).fill("0.31");
    await alice.getByLabel(/^Discount/).fill("0.50");
    await alice.getByLabel(/^Tip/).fill("0.20");
    if (await alice.getByRole("button", { name: /^Remove item \d+$/ }).count() === 0) {
      await alice.getByRole("button", { name: "Add item" }).click();
    }

    await alice.getByLabel("Item name for item 1", { exact: true }).fill("Bread");
    await alice.getByLabel("Quantity for item 1", { exact: true }).fill("10");
    await alice.getByLabel("Unit price for item 1", { exact: true }).fill("1");
    await alice.getByLabel("Line total for item 1", { exact: true }).fill("10");
    await alice.getByRole("button", { name: "Continue to Assign Members" }).click();
    const allocationTable = alice.getByRole("table", { name: "Receipt item allocations" });
    await expect(allocationTable.getByRole("columnheader", { name: "Alice Browser" })).toBeVisible();
    await expect(alice.getByRole("button", { name: "Preview shares" })).toBeDisabled();
    await allocationTable.getByRole("textbox", { name: /^Quantity for Alice Browser:/ }).fill("3");
    await expect(alice.getByRole("button", { name: "Preview shares" })).toBeDisabled();
    await allocationTable.getByRole("textbox", { name: /^Quantity for Bob Browser:/ }).fill("7");
    await alice.getByRole("button", { name: "Preview shares" }).click();
    await expect(alice.getByText("Bob Browser / 7.01 USD")).toBeVisible();
    await alice.getByRole("button", { name: "Confirm & Create Expense" }).click();
    await expect(alice.getByText(/Expense \d+ created/)).toBeVisible();
    await expect(alice.getByText("Corrected browser receipt", { exact: true })).toBeVisible();
    expect(await balances()).toEqual(["7.01", "-7.01"]);

    const bobUser = await request.get(api + "/users/me", { headers: bobAuth });
    const pending = await request.post(groupApi + "/payment-requests", {
      headers: aliceAuth, data: { debtor_id: (await bobUser.json()).id, amount: "5.00" },
    });
    expect(pending.status()).toBe(201);
    await paymentScreen(bob);
    await bob.getByLabel("Pending request").selectOption(String((await pending.json()).id));
    await bob.getByLabel("Amount sent outside LedgerSplit").fill("5");
    await bob.getByRole("button", { name: "Report external payment" }).click();
    await expect(bob.getByText(/External payment reported/)).toBeVisible();
    await bob.getByLabel("PNG or JPEG image").setInputFiles({
      name: "synthetic-payment.png", mimeType: "image/png",
      buffer: image(["ZELLE", "AMOUNT: USD 5.00", "REFERENCE: SYNTHETIC123"]),
    });
    await bob.getByRole("button", { name: "Upload for OCR" }).click();
    await expect(bob.getByRole("heading", { name: "Review payment evidence" })).toBeVisible();
    await expect(bob.getByLabel(/^Amount(?:\s*OCR|$)/)).toHaveValue("5.00");
    await bob.getByRole("button", { name: "Check matching" }).click();
    await expect(bob.getByText("No matching warnings.")).toBeVisible();
    const submission = bob.waitForRequest((r) => r.url().includes("/review-payment?submit=true"));
    await bob.getByRole("button", { name: "Submit evidence" }).click();
    await expect(bob.getByText(/Evidence submitted for recipient review/)).toBeVisible();
    const submitted = await submission;
    const repeated = await request.post(api + new URL(submitted.url()).pathname.slice(4) + "?submit=true", {
      headers: bobAuth, data: submitted.postDataJSON(),
    });
    expect(repeated.status()).toBe(200);
    expect(await balances()).toEqual(["7.01", "-7.01"]);

    await paymentScreen(alice);
    const confirming = alice.waitForRequest((r) => r.url().endsWith("/confirm"));
    await alice.getByRole("button", { name: "Confirm money received" }).click();
    await expect(alice.getByText("Receipt of payment confirmed.")).toBeVisible();
    expect(await balances()).toEqual(["2.01", "-2.01"]);
    const confirm = await confirming;
    expect((await request.post(api + new URL(confirm.url()).pathname.slice(4), { headers: aliceAuth })).status()).toBe(409);
    expect(await balances()).toEqual(["2.01", "-2.01"]);
    await expect.poll(() => bob.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  } finally {
    await Promise.allSettled([desktop.close(), mobile.close()]);
  }
});
