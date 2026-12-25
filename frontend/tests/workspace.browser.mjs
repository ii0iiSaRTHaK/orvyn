import assert from "node:assert/strict";
import { chromium } from "playwright";

const browser = await chromium.launch({ channel: "chrome", headless: true });
const origin = process.env.ORVYN_TEST_URL || "http://127.0.0.1:18771";
try {
  for (const viewport of [{ width: 1440, height: 900 }, { width: 768, height: 900 }, { width: 390, height: 844 }]) {
    const context = await browser.newContext({ viewport, acceptDownloads: true });
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.goto(origin);
    const nav = page.getByRole("navigation", { name: "Workspace views" });
    await nav.waitFor();
    const initial = await nav.boundingBox();
    await page.evaluate(() => window.scrollTo(0, 250));
    await page.waitForFunction(() => document.querySelector(".gd-dock")?.dataset.scrollDirection === "down");
    await page.waitForTimeout(300);
    const down = await nav.boundingBox();
    assert.ok(down.y > initial.y, "Dock moves down on downward scrolling");
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForFunction(() => document.querySelector(".gd-dock")?.dataset.scrollDirection === "up");
    await nav.getByRole("link", { name: "Playbooks" }).click();
    await page.getByRole("button", { name: "Use playbook" }).first().click();
    await page.getByRole("button", { name: "Check this step" }).click();
    await page.getByRole("button", { name: "Improved", exact: true }).click();
    await page.getByRole("button", { name: "Check this step" }).click();
    await page.getByRole("button", { name: "Resolved", exact: true }).click();
    await page.getByText("Issue resolved", { exact: true }).waitFor();
    await page.getByRole("button", { name: "Audio devices" }).click();
    await page.getByRole("button", { name: "Show example" }).click();
    await page.getByText("Example speakers", { exact: true }).waitFor();
    await nav.getByRole("link", { name: "Activity" }).click();
    await page.getByLabel("Before you started (optional)").fill("Speakers were silent");
    await page.getByRole("button", { name: "Save case" }).click();
    await page.getByText("Case saved in this browser.").waitFor();
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download report" }).click();
    assert.equal((await download).suggestedFilename(), "orvyn-troubleshooting-report.txt");
    await page.reload();
    await page.getByRole("button", { name: "Resume" }).click();
    await page.getByText("Issue resolved", { exact: true }).waitFor();
    if (!(await (await page.request.get(origin + "/api/chat")).json()).enabled) {
      await page.getByRole("button", { name: "New session" }).click();
      await page.getByLabel("Describe the issue").fill("My speakers have no sound");
      await page.getByRole("button", { name: "Get help" }).click();
      await page.getByText("Open the Sound page", { exact: true }).waitFor();
    }
    assert.deepEqual(errors, []);
    await context.close();
    console.log(`PASS ${viewport.width}×${viewport.height}`);
  }
} finally { await browser.close(); }
