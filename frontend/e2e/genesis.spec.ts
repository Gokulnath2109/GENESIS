import { expect, test } from "@playwright/test";

test.describe("PROJECT GENESIS Module 01 Critical Journeys", () => {
  test("redirects unauthenticated user to login and completes mock sign-in to overview", async ({
    page,
  }) => {
    await page.goto("/overview");
    await expect(page).toHaveURL(/\/login/);

    await page.getByRole("button", { name: /continue with dev mock researcher/i }).click();
    await expect(page).toHaveURL(/\/overview/);
    await expect(page.getByText(/scientific discovery workspace/i)).toBeVisible();
  });

  test("navigates across core research pages and creates a project", async ({ page }) => {
    await page.goto("/login");
    await page.getByRole("button", { name: /continue with dev mock researcher/i }).click();
    await expect(page).toHaveURL(/\/overview/);

    // Navigate to New Research
    await page.getByRole("link", { name: /start new research/i }).click();
    await expect(page).toHaveURL(/\/research\/new/);

    await page.getByLabel(/research project title/i).fill("Automated Catalyst Discovery");
    await page
      .getByLabel(/primary research question/i)
      .fill("Which bimetallic facets optimize ammonia synthesis at low pressure?");
    await page
      .getByLabel(/research objectives/i)
      .fill("Screen Fe-Ru alloys\nValidate adsorption energy trends");
    await page
      .getByLabel(/project description/i)
      .fill("Multi-agent literature and descriptor study for low-pressure ammonia catalysis.");

    await page.getByRole("button", { name: /review & create project/i }).click();
    await page.getByRole("button", { name: /confirm & submit/i }).click();

    await expect(page).toHaveURL(/\/research\/prj-/);
    await expect(page.getByText(/automated catalyst discovery/i)).toBeVisible();

    // Agent Monitor
    await page.getByRole("link", { name: /agent monitor/i }).click();
    await expect(page).toHaveURL(/\/agents/);
    await expect(page.getByText(/multi-agent workflow monitor/i)).toBeVisible();

    // Reports
    await page.getByRole("link", { name: /research reports/i }).click();
    await expect(page).toHaveURL(/\/reports/);
    await expect(page.getByText(/research reports library/i)).toBeVisible();
  });
});
