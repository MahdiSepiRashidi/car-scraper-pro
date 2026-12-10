const fs = require("fs");
const path = require("path");
const puppeteer = require("puppeteer-core");

const CHROME =
  process.env.CHROME_PATH ||
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";

const WIDTH = 1600;
const HEIGHT = 900;
const SCALE = 2;

const html = `<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  @font-face {
    font-family: "Cover Sans";
    src: url("file:///C:/Windows/Fonts/segoeui.ttf");
    font-weight: 400;
  }
  @font-face {
    font-family: "Cover Sans";
    src: url("file:///C:/Windows/Fonts/segoeuib.ttf");
    font-weight: 700;
  }
  @font-face {
    font-family: "Cover Sans";
    src: url("file:///C:/Windows/Fonts/seguibl.ttf");
    font-weight: 900;
  }
  * { margin: 0; padding: 0; box-sizing: border-box; }
  html, body { width: ${WIDTH}px; height: ${HEIGHT}px; overflow: hidden; }
  body {
    font-family: "Cover Sans", "Segoe UI", Arial, sans-serif;
    background:
      radial-gradient(circle at 15% 20%, rgba(56,189,248,0.22), transparent 45%),
      radial-gradient(circle at 85% 80%, rgba(45,212,191,0.20), transparent 45%),
      linear-gradient(135deg, #0b1220 0%, #0f1b2e 45%, #0a1424 100%);
    color: #e8eef7;
    position: relative;
  }
  .grid {
    position: absolute; inset: 0;
    background-image:
      linear-gradient(rgba(148,163,184,0.07) 1px, transparent 1px),
      linear-gradient(90deg, rgba(148,163,184,0.07) 1px, transparent 1px);
    background-size: 48px 48px;
    mask-image: radial-gradient(circle at 50% 40%, #000 40%, transparent 85%);
  }
  .wrap {
    position: relative; z-index: 2;
    width: 100%; height: 100%;
    padding: 84px 96px;
    display: flex; flex-direction: column; justify-content: space-between;
  }
  .top { display: flex; align-items: center; gap: 18px; }
  .logo {
    width: 54px; height: 54px; border-radius: 15px;
    background: linear-gradient(135deg, #38bdf8, #2dd4bf);
    display: flex; align-items: center; justify-content: center;
    font-size: 30px; box-shadow: 0 10px 30px rgba(45,212,191,0.35);
  }
  .brand { font-size: 22px; font-weight: 800; letter-spacing: 0.5px; }
  .brand span { color: #2dd4bf; }
  .pill {
    margin-left: auto;
    font-size: 15px; font-weight: 600; color: #a5f3fc;
    border: 1px solid rgba(56,189,248,0.4);
    background: rgba(56,189,248,0.10);
    padding: 9px 18px; border-radius: 999px;
    letter-spacing: 0.4px;
  }
  .mid { max-width: 1180px; }
  .kicker {
    font-size: 20px; font-weight: 700; letter-spacing: 3px;
    text-transform: uppercase; color: #38bdf8; margin-bottom: 26px;
  }
  h1 {
    font-size: 84px; line-height: 1.05; font-weight: 900;
    letter-spacing: -1.5px; margin-bottom: 30px;
  }
  h1 .grad {
    background: linear-gradient(120deg, #38bdf8 0%, #2dd4bf 60%, #5eead4 100%);
    -webkit-background-clip: text; background-clip: text;
    -webkit-text-fill-color: transparent;
  }
  .sub {
    font-size: 27px; line-height: 1.5; font-weight: 400;
    color: #c3cfe0; max-width: 980px;
  }
  .bottom { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
  .chip {
    font-size: 17px; font-weight: 600; color: #dbeafe;
    border: 1px solid rgba(148,163,184,0.28);
    background: rgba(148,163,184,0.10);
    padding: 11px 20px; border-radius: 12px;
  }
  .dot { color: #2dd4bf; margin: 0 2px; }
  .footer {
    position: absolute; right: 96px; bottom: 84px;
    text-align: right; z-index: 2;
  }
  .footer .url { font-size: 26px; font-weight: 800; color: #e8eef7; }
  .footer .url span { color: #2dd4bf; }
  .footer .tag { font-size: 15px; color: #94a3b8; margin-top: 6px; letter-spacing: 0.5px; }
  .orb {
    position: absolute; border-radius: 50%; filter: blur(60px); z-index: 1;
  }
  .orb.a { width: 420px; height: 420px; background: rgba(56,189,248,0.28); top: -120px; right: 8%; }
  .orb.b { width: 360px; height: 360px; background: rgba(45,212,191,0.22); bottom: -140px; left: 4%; }
</style>
</head>
<body>
  <div class="grid"></div>
  <div class="orb a"></div>
  <div class="orb b"></div>
  <div class="wrap">
    <div class="top">
      <div class="logo">🚗</div>
      <div class="brand">Boom<span>Deal</span></div>
      <div class="pill">● LIVE IN PRODUCTION</div>
    </div>

    <div class="mid">
      <div class="kicker">AI-Powered Car Marketplace Aggregator</div>
      <h1>Search <span class="grad">49,000+ cars</span><br/>across 3 marketplaces<br/>— just by asking.</h1>
      <p class="sub">A live full-stack web app that unifies scattered used-car listings into one
      portal, with an AI assistant that answers plain-English questions and returns only real,
      available cars.</p>
    </div>

    <div class="bottom">
      <div class="chip">Django</div>
      <div class="chip">Angular 19</div>
      <div class="chip">PostgreSQL</div>
      <div class="chip">Celery + Redis</div>
      <div class="chip">LLM / OpenRouter</div>
      <div class="chip">Web Scraping</div>
    </div>
  </div>

  <div class="footer">
    <div class="url">boomdeal<span>.net</span></div>
    <div class="tag">Full-stack · AI integration · Production deployment</div>
  </div>
</body>
</html>`;

(async () => {
  const tmp = path.resolve(".cover-tmp.html");
  fs.writeFileSync(tmp, html, "utf8");

  const browser = await puppeteer.launch({
    executablePath: CHROME,
    headless: "new",
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--allow-file-access-from-files", "--font-render-hinting=none"],
  });

  const page = await browser.newPage();
  await page.setViewport({ width: WIDTH, height: HEIGHT, deviceScaleFactor: SCALE });
  await page.goto("file://" + tmp.replace(/\\/g, "/"), { waitUntil: "networkidle0" });
  // Give webfonts a moment; fall back to system fonts if offline.
  try { await page.evaluate(() => document.fonts && document.fonts.ready); } catch (_) {}
  await new Promise((r) => setTimeout(r, 600));

  const out = path.resolve("docs/upwork/cover.png");
  await page.screenshot({ path: out, type: "png", clip: { x: 0, y: 0, width: WIDTH, height: HEIGHT } });
  await page.close();
  await browser.close();
  fs.unlinkSync(tmp);
  console.log("Rendered:", out);
})().catch((err) => {
  console.error("Cover render failed:", err);
  process.exit(1);
});
