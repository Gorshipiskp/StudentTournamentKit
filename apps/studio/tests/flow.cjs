/** Run against an isolated Studio in training mode. Never target tournament data. */
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const path = require("node:path");
const out = process.env.STUDIO_SHOTS;
async function test(browser) {
  const url = "http://127.0.0.1:8788/";
  const p = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const errors = [];
  const observe = (page) => {
    page.on("pageerror", (e) => {
      errors.push(e);
      console.error(String(e));
    });
    page.setDefaultTimeout(4500);
  };
  observe(p);
  const a = (key, page = p) => page.locator('[data-act="' + key + '"]');
  const click = async (key, page = p) => {
    console.log(">", key);
    await a(key, page).first().click();
    await page.waitForTimeout(140);
  };
  const field = (key) => p.locator('[name="' + key + '"]');
  const submit = async () => {
    await p.locator("dialog form button:not([type])").click();
    await p.locator("dialog").waitFor({ state: "hidden" });
  };
  const snap = async (name, page = p, target = "") => {
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(170);
    assert.ok(
      await page.evaluate(() => document.body.scrollWidth <= innerWidth + 2),
      name + " overflows",
    );
    if (out)
      await (target ? page.locator(target) : page).screenshot({
        path: path.join(out, name + ".png"),
      });
  };
  const invite = async (key, width, height) => {
    await click("link:" + key);
    const share = await field("share").inputValue();
    await click("close");
    const other = await browser.newPage({ viewport: { width, height } });
    observe(other);
    await other.goto(share);
    return other;
  };
  await p.goto(url);
  await click("list");
  await click("sample");
  await snap("overview");
  await click("design");
  await p.click('[data-theme="1"]');
  await field("caption").fill("Клуб киберспорта");
  await field("bottom").check();
  await snap("design");
  const file = p.waitForEvent("download");
  await p.click('[data-choice="export"]');
  const themePath = await (await file).path();
  await p.click('[data-choice="reset"]');
  assert.equal(await field("caption").inputValue(), "");
  await p.locator("#designFile").setInputFiles(themePath);
  await p.locator("#look .partner").waitFor();
  await p.setViewportSize({ width: 390, height: 844 });
  await snap("designPhone");
  assert.equal(
    await p
      .locator("dialog")
      .evaluate((node) => node.scrollWidth <= node.clientWidth + 1),
    true,
  );
  await p.setViewportSize({ width: 1440, height: 960 });
  await p.click('[data-choice="save"]');
  await p.locator("dialog").waitFor({ state: "hidden" });
  await p.reload();
  await click("go:overlay");
  assert.equal(
    await p.locator(".lower .partner").innerText(),
    "Клуб киберспорта",
  );
  await snap("custom", p, ".frame");
  await click("go:cup");
  await click("design");
  await p.click('[data-choice="reset"]');
  await p.click('[data-choice="save"]');
  await p.locator("dialog").waitFor({ state: "hidden" });
  await p.reload();
  await click("go:watch");
  await snap("watch");
  await click("go:cup");
  await click("tab:2");
  await snap("squads");
  await click("tab:3");
  await snap("setup");
  assert.equal(await p.locator(".setupCards article").count(), 4);
  await click("tab:0");
  await click("buy");
  await click("go:director");
  await click("check:video");
  await snap("desk");
  await p.setViewportSize({ width: 390, height: 844 });
  await snap("phoneDesk");
  await p.setViewportSize({ width: 1440, height: 960 });
  await click("go:overlay");
  await snap("buy", p, ".frame");
  assert.equal(await p.locator(".cash").count(), 10);
  assert.equal(await p.locator(".gun").count(), 10);
  await click("go:director");
  await click("cut");
  await click("go:overlay");
  await snap("teams", p, ".frame");
  await click("go:director");
  await click("preview:game");
  await click("cut");
  await click("go:access");
  await click("hours:4");
  const judge = await invite("judge", 390, 844);
  const overlay = await invite("overlay", 1920, 1080);
  await overlay.locator(".hud.buy").first().waitFor();
  assert.equal(await overlay.locator("header:visible").count(), 0);
  assert.equal(await overlay.locator(".cast.transparent").count(), 1);
  await snap("source", overlay);
  await snap("roles");
  await snap("judge", judge);
  await click("review", judge);
  await snap("requested", judge);
  await click("pause", judge);
  await snap("paused", judge);
  await click("resume", judge);
  await a("review", judge).waitFor();
  await click("revoke:overlay");
  await submit();
  await overlay.locator(".frame").waitFor({ state: "detached" });
  await overlay.close();
  await judge.close();
  await click("list");
  async function create(format, count) {
    await click("new");
    await field("name").fill(
      format === "show" ? "Кубок факультетов" : "Кубок кампуса",
    );
    await field("count").selectOption(String(count));
    await field("size").selectOption("1");
    await field("format").selectOption(format);
    if (format === "bo1") await snap("new");
    await submit();
    for (let n = 0; n < count; n++) {
      await click("team:" + n);
      await field("name").fill(["NORTH", "FLARE", "PRISM", "VECTOR"][n]);
      await field("nick0").fill(["nix", "zeta", "foil", "rush"][n]);
      await submit();
    }
    await click("seed");
    await submit();
  }
  await create("bo1", 4);
  for (let i = 0; i < 3; i++) {
    if (i) await click("next");
    await click("start");
    await click("point:" + (i === 1 ? 1 : 0));
    await click("result");
    await submit();
  }
  await click("tab:1");
  await snap("bracket");
  await click("tab:0");
  const download = p.waitForEvent("download");
  await click("export");
  const protocol = JSON.parse(
    require("node:fs").readFileSync(await (await download).path()),
  );
  assert.equal(protocol.tournament.champion, 0);
  await p.reload();
  await a("export").waitFor();
  await click("go:overlay");
  await snap("final", p, ".frame");
  await click("list");
  await create("show", 2);
  await click("duel");
  await submit();
  for (const n of [0, 1, 0]) await click("duel_point:" + n);
  await click("ban:nuke");
  await click("go:overlay");
  await snap("veto", p, ".frame");
  await click("go:cup");
  await p.setViewportSize({ width: 375, height: 844 });
  await snap("phoneCup");
  assert.deepEqual(errors, []);
  console.log("OK · champion, protocol, roles, veto, saved state");
}
(async () => {
  const b = await chromium.launch({
    channel: process.env.STUDIO_BROWSER || "chrome",
    headless: true,
  });
  try {
    await test(b);
  } finally {
    await b.close();
  }
})().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
