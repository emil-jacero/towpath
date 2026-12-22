// Does in a browser what a person does:  node press.mjs <address> <picture> <step>...
// Fails when the page asks for an address that is not on this computer.
// Steps: press=<name of a button>  write=<text into the field that has the focus, or the last one>  secret=<value>  send=  wait=<ms>
import { createRequire } from "node:module";
import { existsSync, readdirSync } from "node:fs";
import { homedir } from "node:os";
const { chromium } = createRequire(process.env.PLAYWRIGHT + "/")("playwright-core");
const base = homedir() + "/.cache/ms-playwright/";
const found = readdirSync(base).filter((d) => d.startsWith("chromium_headless_shell")).flatMap((d) =>
  readdirSync(base + d).map((e) => `${base}${d}/${e}/chrome-headless-shell`)).find(existsSync);
const browser = await chromium.launch({ executablePath: found });
const page = await browser.newPage({ viewport: { width: 1300, height: 900 } });
page.setDefaultTimeout(8000);
let bad = 0;
const away = new Set();
page.on("request", (r) => { const u = new URL(r.url()); if (/^(http|ws)/.test(u.protocol) && !["localhost", "127.0.0.1"].includes(u.hostname)) away.add(u.hostname); });
try {
  await page.goto(process.argv[2]);
  for (const step of process.argv.slice(4)) {
    const [does, ...rest] = step.split("=");
    const what = rest.join("=");
    if (does === "press") await page.getByRole("button", { name: what, exact: true }).last().click();
    if (does === "secret") await page.locator("input[type=password]").last().fill(what);
    if (does === "write") { await page.locator("textarea:visible, [contenteditable=true]:visible").last().click(); await page.keyboard.type(what); }
    if (does === "send") await page.keyboard.press("Control+Enter");
    if (does === "wait") await page.waitForTimeout(Number(what));
  }
  await page.waitForTimeout(700);
} catch (e) {
  bad = 1;
  console.log(String(e).split("\n")[0], "| buttons:", (await page.getByRole("button").allInnerTexts()).map((s) => s.trim()).filter(Boolean).join(" | "));
}
if (away.size) { bad = 1; console.log("the page asked for", [...away].join(", ")); }
await page.screenshot({ path: process.argv[3] });
await browser.close();
process.exit(bad);
