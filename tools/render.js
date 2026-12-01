// Renders src/*.html to PNGs in docs/assets using headless Edge.
const puppeteer = require('puppeteer-core');
const path = require('path');
const { pathToFileURL } = require('url');

const REPO = process.argv[2];
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';

(async () => {
  const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ['--no-sandbox'] });
  const shots = [
    { file: 'boarding-pass.html', query: '', out: 'boarding-pass.png', w: 1600, h: 700 },
    { file: 'card.html', query: '?stage=1', out: 'card1.png', w: 768, h: 1024 },
    { file: 'card.html', query: '?stage=2', out: 'card2.png', w: 768, h: 1024 },
    { file: 'card.html', query: '?stage=3', out: 'card3.png', w: 768, h: 1024 },
  ];
  for (const s of shots) {
    const page = await browser.newPage();
    await page.setViewport({ width: s.w, height: s.h, deviceScaleFactor: 1 });
    await page.goto(pathToFileURL(path.join(REPO, 'src', s.file)).href + s.query);
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: path.join(REPO, 'docs', 'assets', s.out), omitBackground: s.out !== 'boarding-pass.png' });
    console.log('wrote', s.out);
    await page.close();
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
