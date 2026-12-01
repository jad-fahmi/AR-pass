// Renders src/explanation.html to a one-page A4 PDF in the project root.
// Usage (from tools/):  node explanation.js ..  [output file name]
const puppeteer = require('puppeteer-core');
const path = require('path');
const { pathToFileURL } = require('url');

const REPO = path.resolve(process.argv[2] || '..');
const OUT = path.join(REPO, process.argv[3] || 'FULL NAME MATRIC NUMBER.pdf');
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';

(async () => {
  const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ['--no-sandbox'] });
  const page = await browser.newPage();
  await page.goto(pathToFileURL(path.join(REPO, 'src', 'explanation.html')).href);
  await page.evaluate(() => document.fonts.ready);
  await page.pdf({ path: OUT, format: 'A4', printBackground: true, margin: { top: 0, right: 0, bottom: 0, left: 0 } });
  await browser.close();
  console.log('wrote', OUT);
})().catch(e => { console.error(e); process.exit(1); });
