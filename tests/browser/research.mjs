import { chromium, expect } from "@playwright/test";
import { spawn } from "node:child_process";
import { randomBytes, randomUUID } from "node:crypto";
import { createInterface } from "node:readline";
import { existsSync } from "node:fs";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";

const root = process.cwd();
const p10 = process.env.RESEARCH_RELEASE === "P10";
const output = path.join(root, "docs", p10 ? "p10-browser" : "release-browser");
const email = "qa-" + randomUUID() + "@example.org";
const password = randomBytes(30).toString("hex");
const python =
  process.platform === "win32"
    ? ".venv/Scripts/python.exe"
    : ".venv/bin/python";
const server = spawn(
  path.resolve(root, "backend", python),
  ["-m", "scripts.browser_test_server"],
  {
    cwd: path.join(root, "backend"),
    env: {
      ...process.env,
      QA_EMAIL: email,
      QA_PASSWORD: password,
      JWT_SECRET: randomBytes(64).toString("hex"),
    },
    stdio: ["ignore", "pipe", "inherit"],
    windowsHide: true,
  },
);
let browser;
const results = [];
try {
  const port = await new Promise((resolve, reject) => {
    const timer = setTimeout(
      () => reject(Error("QA API startup timeout")),
      25000,
    );
    server.once("exit", (code) => {
      clearTimeout(timer);
      reject(Error("QA API exited " + code));
    });
    createInterface({ input: server.stdout }).on("line", (line) => {
      if (/^QA_PORT=\d+$/.test(line)) {
        clearTimeout(timer);
        resolve(Number(line.slice(8)));
      }
    });
  });
  const chrome = "C:/Program Files/Google/Chrome/Application/chrome.exe";
  browser = await chromium.launch({
    headless: true,
    ...(existsSync(chrome) ? { executablePath: chrome } : {}),
  });
  await mkdir(output, { recursive: true });
  for (const [label, width, height] of [
    ["desktop", 1440, 900],
    ["tablet", 768, 1024],
    ["mobile", 390, 844],
  ]) {
    const page = await browser.newPage({
      viewport: { width, height },
      acceptDownloads: true,
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text());
    });
    async function layout() {
      const fits = await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      );
      expect(fits, "Document overflow at " + label).toBe(true);
    }
    async function nav(name) {
      const menu = page.getByRole("button", { name: "Toggle navigation" });
      if (await menu.isVisible()) await menu.click();
      await page
        .getByRole("navigation")
        .getByRole("link", { name, exact: true })
        .click();
      await expect(
        page.getByRole("heading", { name, exact: true }),
      ).toBeVisible();
    }
    await page.goto("http://127.0.0.1:" + port);
    await page.getByRole("button", { name: "Continue as guest" }).click();
    await expect(
      page.getByRole("heading", { name: "Dataset coverage" }),
    ).toBeVisible({ timeout: 20000 });
    await page.reload();
    await expect(
      page.getByRole("heading", { name: "Dataset coverage" }),
    ).toBeVisible();
    const guestMenu = page.getByRole("button", { name: "Toggle navigation" });
    if (await guestMenu.isVisible()) await guestMenu.click();
    await page.getByRole("button", { name: "Sign out" }).click();
    await page.getByLabel("Email", { exact: true }).fill(email);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(
      page.getByRole("heading", { name: "Dataset coverage" }),
    ).toBeVisible({ timeout: 20000 });
    await expect(page.locator(".rs-cards a")).toHaveCount(4);
    await layout();
    await page.screenshot({ path: path.join(output, label + "-overview.png") });
    await nav("Pedigree Engine");
    const search = page.getByRole("textbox", { name: "Search Studbook horse" });
    await search.fill("no-such-horse-xyz");
    await expect(
      page.getByText("No matching horses", { exact: true }),
    ).toBeVisible();
    await search.fill("AHF-00001");
    const select = page.getByRole("combobox", {
      name: "Studbook horse",
      exact: true,
    });
    await select.selectOption("AHF-00001");
    await expect(page.locator(".rs-cell button")).toHaveCount(30);
    await page.getByRole("button", { name: "Zoom in" }).click();
    await page.locator(".rs-cell button").first().click();
    await expect(page.locator(".rs-detail")).toBeVisible();
    await page.getByRole("button", { name: "Reset", exact: true }).click();
    await page
      .getByRole("combobox", { name: "Compare ancestry" })
      .selectOption("AHF-00002");
    await expect(page.getByText(/shared identities/)).toBeVisible();
    await layout();
    await page.locator(".rs-graph").scrollIntoViewIfNeeded();
    await page.screenshot({ path: path.join(output, label + "-pedigree.png") });
    await nav("COI Engine");
    await page
      .getByRole("textbox", { name: "Search Studbook horse" })
      .fill("AHF-00328");
    await page
      .getByRole("combobox", { name: "Studbook horse", exact: true })
      .selectOption("AHF-00328");
    await expect(
      page.getByText(p10 ? "25.00%" : "NOT CALCULABLE", { exact: true }).first(),
    ).toBeVisible();
    await page.getByRole("button", { name: "Prospective offspring" }).click();
    await page.getByLabel("Analysis mode").selectOption("synthetic");
    await page.getByLabel("Use a benchmark pair").selectOption({ index: 1 });
    await page.getByRole("button", { name: "Calculate offspring COI" }).click();
    await expect(page.getByText(/Independent matrix/)).toBeVisible();
    await layout();
    await nav("Genetic Risk Engine");
    await page.getByLabel("Tested condition").selectOption("OAAM1");
    await page
      .getByRole("combobox", {
        name: "Horse for genetic evidence",
        exact: true,
      })
      .selectOption("AHF-00001");
    await expect(page.getByText("Variant-specific laboratory evidence required", { exact: true })).toBeVisible();
    await page.getByLabel("Evidence mode").selectOption("hypothetical");
    await page.getByLabel("Sire genotype").selectOption("1");
    await page.getByLabel("Dam genotype").selectOption("1");
    await expect(page.locator(".rs-outcome b")).toHaveText([
      "25.00%",
      "50.00%",
      "25.00%",
    ]);
    await layout();
    await page.screenshot({
      path: path.join(output, label + "-inheritance.png"),
    });
    await nav("AI Breeding Risk Assessment");
    const chooseParents = async () => {
      await page
        .getByRole("combobox", { name: "Sire", exact: true })
        .selectOption({ index: 1 });
      await page
        .getByRole("combobox", { name: "Dam", exact: true })
        .selectOption({ index: 1 });
    };
    await chooseParents();
    await page.getByRole("button", { name: "Assess mating" }).click();
    await expect(page.getByRole("heading",{name:"Reports",exact:true})).toBeVisible();
    await expect(
      page.getByText(/Research scenarios above are not DNA test results/),
    ).toBeVisible();
    const realDam = page.getByRole("combobox", {name:"Dam",exact:true});
    await realDam.selectOption({index:2});
    await expect(page.getByRole("heading",{name:"Reports",exact:true})).toHaveCount(0);
    await page.getByLabel("Analysis mode").selectOption("hypothetical");
    await chooseParents();
    for (const condition of ["CA", "LFS", "SCID", "OAAM1"]) {
      for (const role of ["sire", "dam"])
        await page
          .getByLabel(condition + " " + role, { exact: true })
          .selectOption(condition === "CA" ? "1" : "0");
    }
    await page.getByRole("button", { name: "Assess mating" }).click();
    await expect(
      page.getByText(/Deterministic demonstration tier/),
    ).toContainText(p10 ? "Complete parental genotypes and a calculable COI are required" : "HIGH");
    await expect(page.locator(".rs-outcome").first().locator("b")).toHaveText([
      "25.00%",
      "50.00%",
      "25.00%",
    ]);

    await page.getByLabel("Analysis mode").selectOption("synthetic");
    await page.getByLabel("Use a benchmark pair").selectOption({ index: 1 });
    await page.getByRole("button", { name: "Assess mating" }).click();
    await expect(
      page.getByRole("heading", { name: "Breeding assessment", exact: true }),
    ).toBeVisible();
    const downloadPromise = page.waitForEvent("download");
    await page
      .getByRole("button", { name: "Download research data · JSON" })
      .click();
    const download = await downloadPromise;
    const report = JSON.parse(await readFile(await download.path(), "utf8"));
    expect(report.model.agreement).toBe(true);
    expect(report.clinical_risk).toBe("UNKNOWN");
    expect(Object.keys(report.diseases)).toHaveLength(4);
    await page
      .getByText("Model evaluation & training evidence", { exact: true })
      .click();
    await expect(
      page.getByRole("columnheader", { name: "Balanced accuracy" }),
    ).toBeVisible();
    await layout();
    await page.screenshot({
      path: path.join(output, label + "-assessment.png"),
    });
    expect(errors).toEqual([]);
    results.push({
      label,
      width,
      height,
      authenticated: true,
      modules: 4,
      assessmentModes: ["real", "hypothetical", "synthetic"],
      report: download.suggestedFilename(),
      consoleErrors: errors,
    });
    console.log("PASS", label, width, height, "four workflows and download");
    await page.close();
  }
  await writeFile(
    path.join(output, "results.json"),
    JSON.stringify(results, null, 2),
  );
} finally {
  if (browser) await browser.close();
  server.kill();
}
