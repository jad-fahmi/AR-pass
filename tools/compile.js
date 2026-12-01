// Compiles docs/assets/boarding-pass.png into docs/assets/targets.mind using MindAR's own compiler, run in headless Edge.
const http = require('http');
const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer-core');

const REPO = process.argv[2];
const DIST = path.join(__dirname, 'node_modules', 'mind-ar', 'dist');
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';

const PAGE = `<!doctype html><html><body><script type="module">
  import { Compiler } from '/mindar-image.prod.js';
  window.compile = async () => {
    const img = new Image(); img.src = '/boarding-pass.png';
    await img.decode();
    const c = new Compiler();
    await c.compileImageTargets([img], p => { window.__progress = p; });
    const buf = await c.exportData();
    let bin = ''; const bytes = new Uint8Array(buf);
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return btoa(bin);
  };
  window.__ready = true;
</script></body></html>`;

const server = http.createServer((req, res) => {
  const u = req.url.split('?')[0];
  if (u === '/' || u === '/compile.html') { res.setHeader('content-type', 'text/html'); return res.end(PAGE); }
  const f = u === '/boarding-pass.png' ? path.join(REPO, 'docs/assets/boarding-pass.png') : path.join(DIST, path.basename(u));
  if (!fs.existsSync(f)) { res.statusCode = 404; return res.end('nf'); }
  res.setHeader('content-type', f.endsWith('.js') ? 'text/javascript' : 'image/png');
  fs.createReadStream(f).pipe(res);
}).listen(0, async () => {
  const port = server.address().port;
  const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const page = await browser.newPage();
    page.on('console', m => console.log('[page]', m.text()));
    page.on('pageerror', e => console.log('[pageerror]', e.message));
    await page.goto(`http://localhost:${port}/compile.html`);
    await page.waitForFunction('window.__ready === true', { timeout: 30000 });
    const poll = setInterval(async () => { try { const p = await page.evaluate('window.__progress'); if (p != null) process.stdout.write(`\rcompiling ${Math.round(p)}%`); } catch {} }, 1500);
    const b64 = await page.evaluate('window.compile()');
    clearInterval(poll);
    const out = path.join(REPO, 'docs/assets/targets.mind');
    fs.writeFileSync(out, Buffer.from(b64, 'base64'));
    console.log(`\nwrote ${out} (${fs.statSync(out).size} bytes)`);
  } catch (e) { console.error('FAILED:', e.message); process.exitCode = 1; }
  await browser.close(); server.close();
});
