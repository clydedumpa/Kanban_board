import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "fs";
import path from "path";

const envPath = path.resolve(process.cwd(), "../.env");
const envFile = (() => {
  try {
    return readFileSync(envPath, "utf-8");
  } catch {
    return "";
  }
})();
const hasOpenRouterKey = /(^|\n)OPENROUTER_API_KEY=.+/m.test(envFile);
const shouldRunLiveAiE2E = process.env.RUN_LIVE_AI_E2E === "1";

const createUniqueUsername = () =>
  `teammate-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;

const login = async (page: Page) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /sign in or create a new user/i })).toBeVisible();
  await page.getByLabel("Username").fill("user");
  await page.getByLabel("Password").fill("password");
  await page.getByRole("button", { name: /^sign in$/i }).click();
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).toBeVisible();
};

const createUser = async (page: Page, username = createUniqueUsername()) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /sign in or create a new user/i })).toBeVisible();
  await page.getByRole("button", { name: /new user/i }).click();
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill("local-pass");
  await page.getByRole("button", { name: /^create user$/i }).click();
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).toBeVisible();
  return username;
};

test("requires login before showing the kanban board", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /sign in or create a new user/i })).toBeVisible();
  await expect(page.locator('[data-testid^="column-"]')).toHaveCount(0);
});

test("logs in with the demo credentials", async ({ page }) => {
  await login(page);
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).toBeVisible();
  await expect(page.locator('[data-testid^="column-"]')).toHaveCount(6);
});

test("rejects invalid credentials", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Username").fill("wrong");
  await page.getByLabel("Password").fill("guess");
  await page.getByRole("button", { name: /^sign in$/i }).click();
  await expect(page.getByText(/invalid credentials/i)).toBeVisible();
  await expect(page.getByRole("heading", { name: /sign in or create a new user/i })).toBeVisible();
});

test("logs out to the sign-in screen", async ({ page }) => {
  await login(page);
  await page.getByRole("button", { name: /log out/i }).click();
  await expect(page.getByRole("heading", { name: /sign in or create a new user/i })).toBeVisible();
});

test("creates a new user and lands on a saved six-column board", async ({ page }) => {
  const username = await createUser(page);

  await expect(page.getByText(username)).toBeVisible();
  await expect(page.locator('[data-testid^="column-"]')).toHaveCount(6);
  await expect(page.getByTestId("column-col-ready")).toBeVisible();
});

test("adds a card to a column after login", async ({ page }) => {
  await createUser(page);
  const firstColumn = page.locator('[data-testid^="column-"]').first();
  const cardTitle = `Playwright card ${Date.now()}`;
  await firstColumn.getByRole("button", { name: /add a card/i }).click();
  await firstColumn.getByPlaceholder("Card title").fill(cardTitle);
  await firstColumn.getByPlaceholder("Details").fill("Added via e2e.");
  await firstColumn.getByRole("button", { name: /add card/i }).click();
  await expect(firstColumn.getByText(cardTitle)).toBeVisible();
  await page.reload();
  await expect(firstColumn.getByText(cardTitle)).toBeVisible();
});

test("moves a card between columns after login", async ({ page }) => {
  await createUser(page);
  const card = page.getByTestId("card-card-1");
  const targetColumn = page.getByTestId("column-col-review");
  const cardBox = await card.boundingBox();
  const columnBox = await targetColumn.boundingBox();
  if (!cardBox || !columnBox) {
    throw new Error("Unable to resolve drag coordinates.");
  }

  await page.mouse.move(
    cardBox.x + cardBox.width / 2,
    cardBox.y + cardBox.height / 2
  );
  await page.mouse.down();
  await page.mouse.move(
    columnBox.x + columnBox.width / 2,
    columnBox.y + 120,
    { steps: 12 }
  );
  await page.mouse.up();
  await expect(targetColumn.getByTestId("card-card-1")).toBeVisible();
});

test("moves a card into an empty column after login", async ({ page }) => {
  await createUser(page);
  const reviewColumn = page.getByTestId("column-col-review");
  const backlogColumn = page.getByTestId("column-col-backlog");
  const setupResponse = await page.evaluate(async () => {
    const response = await fetch("/api/board/cards/card-6/move", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ overId: "col-done" }),
    });
    return {
      ok: response.ok,
      body: await response.json(),
    };
  });

  expect(setupResponse.ok).toBe(true);
  await page.reload();

  await expect(reviewColumn.getByTestId("card-card-6")).toHaveCount(0);
  await expect(reviewColumn.getByText(/drop a card here/i)).toBeVisible();

  const backlogCard = backlogColumn.getByTestId("card-card-1");
  const backlogCardBox = await backlogCard.boundingBox();
  const reviewColumnBox = await reviewColumn.boundingBox();
  if (!backlogCardBox || !reviewColumnBox) {
    throw new Error("Unable to resolve drag coordinates for empty-column drop.");
  }

  await page.mouse.move(
    backlogCardBox.x + backlogCardBox.width / 2,
    backlogCardBox.y + backlogCardBox.height / 2
  );
  await page.mouse.down();
  await page.mouse.move(
    reviewColumnBox.x + reviewColumnBox.width / 2,
    reviewColumnBox.y + 220,
    { steps: 12 }
  );
  await page.mouse.up();

  await expect(reviewColumn.getByTestId("card-card-1")).toBeVisible();
});

test("renames a column with the explicit save flow", async ({ page }) => {
  await createUser(page);
  const column = page.getByTestId("column-col-backlog");
  const input = column.getByLabel("Column title");
  const nextTitle = `Ideas Manual ${Date.now()}`;

  await input.fill(nextTitle);
  await column.getByRole("button", { name: /save/i }).click();
  await expect(input).toHaveValue(nextTitle);
  await page.reload();
  await expect(page.getByTestId("column-col-backlog").getByLabel("Column title")).toHaveValue(
    nextTitle
  );
});

test("renames a column through the AI sidebar", async ({ page }) => {
  test.skip(
    !hasOpenRouterKey || !shouldRunLiveAiE2E,
    "Live AI e2e requires OPENROUTER_API_KEY plus RUN_LIVE_AI_E2E=1."
  );

  await createUser(page);
  const nextTitle = `Ideas ${Date.now()}`;

  await page.getByLabel("Ask the AI").fill(
    `Rename the Backlog column to ${nextTitle} and briefly confirm the change.`
  );
  await page.getByRole("button", { name: /send to ai/i }).click();

  await expect(
    page.getByTestId("column-col-backlog").getByLabel("Column title")
  ).toHaveValue(nextTitle, { timeout: 45_000 });
  await expect(page.getByText(/board updated/i)).toBeVisible();
});
