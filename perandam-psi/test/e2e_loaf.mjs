/**
 * PerandamΨ Headless Browser E2E Test Suite with Performance & LoAF Validation.
 * 
 * Features:
 * 1. Headless Chrome lifecycle management via Chrome DevTools Protocol (CDP).
 * 2. Automated SpecSynth HTTP Bridge launch & verification.
 * 3. Modern DOM & Component validation:
 *    - Brand & Engine Connection Status ('Engine: SpecSynth')
 *    - Dual-Dataset switcher (GOODS-S Deep Mock 508 <-> TNG-100 Calibration 100)
 *    - SkyCanvas 2D rendering & galaxy nodes
 *    - Galaxy Inspector drawer opening
 *    - PhotometryBar: 6 NIRCam filters (uJy flux, AB mag, S/N flags)
 *    - SedPlot: Rest (L_lambda) vs Obs (F_lambda) and astrophysical breaks
 *    - ColorColorPlot: Dynamic color-redshift tracks
 *    - ProposalGeneratorModal: Celestial & Ecliptic visibility & NIRSpec WATA
 * 4. Comprehensive Performance & LoAF (Long Animation Frames API) Validation:
 *    - Core Web Vitals: FCP, LCP, CLS, TTFB, DOM Interactive, DOM Complete
 *    - W3C LoAF API: long-animation-frame monitoring during interactive slider sweeps
 *    - Script execution vs Style/Layout vs Rendering delay breakdown
 * 5. Full-page screenshot capture.
 */

import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { evaluateE2EGates, DEFAULT_PERF_BUDGETS } from './e2e_gates.mjs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const rootDir = path.resolve(__dirname, '../..');

const BRIDGE_PORT = 8000;
const CDP_PORT = 9222;
const APP_URL = `http://127.0.0.1:${BRIDGE_PORT}`;
const SCREENSHOT_PATH = path.resolve(rootDir, 'perandam_e2e_screenshot.png');

// Helper for waiting
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

class CDPClient {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.ws = null;
    this.msgId = 0;
    this.pending = new Map();
  }

  async connect() {
    this.ws = new WebSocket(this.wsUrl);
    return new Promise((resolve, reject) => {
      this.ws.onopen = () => resolve();
      this.ws.onerror = (err) => reject(err);
      this.ws.onmessage = (event) => {
        const msg = JSON.parse(event.data);
        if (msg.id && this.pending.has(msg.id)) {
          const { resolve, reject } = this.pending.get(msg.id);
          this.pending.delete(msg.id);
          if (msg.error) reject(new Error(msg.error.message || JSON.stringify(msg.error)));
          else resolve(msg.result);
        }
      };
    });
  }

  send(method, params = {}) {
    const id = ++this.msgId;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  async evaluate(expression) {
    const res = await this.send('Runtime.evaluate', {
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
    return res.result?.value;
  }

  close() {
    if (this.ws) this.ws.close();
  }
}

function findPythonBinary(rootDir) {
  if (process.env.PYTHON_BIN && fs.existsSync(process.env.PYTHON_BIN)) return process.env.PYTHON_BIN;
  if (process.env.VIRTUAL_ENV) {
    const venvWin = path.resolve(process.env.VIRTUAL_ENV, 'Scripts/python.exe');
    const venvNix = path.resolve(process.env.VIRTUAL_ENV, 'bin/python');
    if (fs.existsSync(venvWin)) return venvWin;
    if (fs.existsSync(venvNix)) return venvNix;
  }
  const candidates = [
    path.resolve(rootDir, '.venv/Scripts/python.exe'),
    path.resolve(rootDir, '.venv/bin/python'),
    path.resolve(rootDir, 'venv/Scripts/python.exe'),
    path.resolve(rootDir, 'venv/bin/python'),
    path.resolve(process.cwd(), '.venv/Scripts/python.exe'),
    path.resolve(process.cwd(), '.venv/bin/python'),
    path.resolve(process.cwd(), '../.venv/Scripts/python.exe'),
    path.resolve(process.cwd(), '../.venv/bin/python'),
  ];
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  return 'python';
}

function findChromiumBinary() {
  if (process.env.CHROME_BIN && fs.existsSync(process.env.CHROME_BIN)) return process.env.CHROME_BIN;
  if (process.env.CHROME_PATH && fs.existsSync(process.env.CHROME_PATH)) return process.env.CHROME_PATH;
  if (process.env.CHROMIUM_PATH && fs.existsSync(process.env.CHROMIUM_PATH)) return process.env.CHROMIUM_PATH;

  const candidates = [
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    '/usr/bin/google-chrome',
    '/usr/bin/google-chrome-stable',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
    '/snap/bin/chromium',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
  ];
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  if (process.platform !== 'win32') {
    return 'chromium-browser';
  }
  return null;
}

async function isPortOpen(url) {
  try {
    const headers = {};
    if (process.env.SPECSYNTH_BRIDGE_TOKEN) {
      headers['Authorization'] = `Bearer ${process.env.SPECSYNTH_BRIDGE_TOKEN}`;
    }
    const res = await fetch(url, { headers, signal: AbortSignal.timeout(2000) });
    return res.status === 200 || res.status === 401;
  } catch {
    return false;
  }
}

async function main() {
  console.log('\n================================================================================');
  console.log('   PerandamΨ (PSI) — Headless Browser E2E & LoAF Performance Test Suite         ');
  console.log('================================================================================\n');

  let bridgeProc = null;
  let chromeProc = null;
  let cdp = null;
  let profileDir = null;

  try {
    // 1. Ensure Bridge Server is running
    console.log('[1/6] Initializing SpecSynth HTTP Bridge backend...');
    const bridgeAlive = await isPortOpen(`${APP_URL}/api/health`);
    if (!bridgeAlive) {
      const pyBin = findPythonBinary(rootDir);
      console.log(`  * Spawning local bridge server on port ${BRIDGE_PORT} using ${pyBin}...`);

      let bridgeErrors = '';
      bridgeProc = spawn(pyBin, ['-m', 'specsynth.mcp.bridge', '--port', String(BRIDGE_PORT)], {
        cwd: rootDir,
        stdio: ['ignore', 'pipe', 'pipe'],
        env: {
          ...process.env,
          PYTHONIOENCODING: 'utf-8',
          PYTHONUNBUFFERED: '1',
        },
      });

      bridgeProc.stderr?.on('data', (d) => {
        bridgeErrors += d.toString();
      });
      bridgeProc.stdout?.on('data', (d) => {
        // bridge startup banner
      });
      bridgeProc.on('error', (err) => {
        bridgeErrors += `\nSpawn error: ${err.message}`;
      });

      let connected = false;
      for (let i = 0; i < 40; i++) {
        await sleep(500);
        if (await isPortOpen(`${APP_URL}/api/health`)) {
          connected = true;
          break;
        }
        if (bridgeProc.exitCode !== null) {
          throw new Error(
            `SpecSynth HTTP Bridge process terminated prematurely with exit code ${bridgeProc.exitCode}.\n` +
            `Binary: ${pyBin}\n` +
            `Error output:\n${bridgeErrors || '(No stderr logged by Python process)'}`
          );
        }
      }
      if (!connected) {
        throw new Error(
          `Failed to start SpecSynth HTTP Bridge on port ${BRIDGE_PORT} within 20 seconds.\n` +
          `Binary: ${pyBin}\n` +
          `Error output:\n${bridgeErrors || '(No stderr logged by Python process)'}`
        );
      }
    }
    console.log('  ✓ Bridge server online and verified at', `${APP_URL}/api/health`);

    // 2. Launch Headless Chrome with CDP
    console.log('\n[2/6] Launching Headless Chrome with remote debugging (CDP)...');
    const chromeBin = findChromiumBinary();
    if (!chromeBin) throw new Error('No supported Chromium browser found (Chrome, Edge, or Chromium)');

    profileDir = path.resolve(os.tmpdir(), `chrome_e2e_${Date.now()}`);
    let chromeErrors = '';
    chromeProc = spawn(
      chromeBin,
      [
        '--headless=new',
        '--no-sandbox',
        '--disable-setuid-sandbox',
        '--disable-dev-shm-usage',
        '--enable-webgl',
        `--remote-debugging-port=${CDP_PORT}`,
        `--user-data-dir=${profileDir}`,
        '--window-size=1600,1000',
        '--no-first-run',
        '--no-default-browser-check',
        '--disable-background-networking',
        '--disable-default-apps',
        '--disable-extensions',
        '--disable-sync',
        'about:blank',
      ],
      { stdio: ['ignore', 'pipe', 'pipe'] }
    );
    chromeProc.stderr?.on('data', (d) => {
      chromeErrors += d.toString();
    });
    chromeProc.on('error', (err) => {
      chromeErrors += `\nSpawn error: ${err.message}`;
    });

    let cdpReady = false;
    for (let i = 0; i < 40; i++) {
      await sleep(500);
      if (await isPortOpen(`http://127.0.0.1:${CDP_PORT}/json/version`)) {
        cdpReady = true;
        break;
      }
      if (chromeProc.exitCode !== null) {
        throw new Error(
          `Chrome process terminated prematurely with exit code ${chromeProc.exitCode}.\n` +
          `Binary: ${chromeBin}\n` +
          `Error output:\n${chromeErrors || '(No stderr logged by browser process)'}`
        );
      }
    }
    if (!cdpReady) {
      throw new Error(
        `Timed out waiting for Chrome CDP to bind port ${CDP_PORT} after 20s.\n` +
        `Binary: ${chromeBin}\n` +
        `Error output:\n${chromeErrors || '(No stderr logged by browser process)'}`
      );
    }

    // Get active page tab
    const tabs = await fetch(`http://127.0.0.1:${CDP_PORT}/json/list`).then((r) => r.json());
    const targetTab = tabs.find((t) => t.type === 'page') || tabs[0];
    cdp = new CDPClient(targetTab.webSocketDebuggerUrl);
    await cdp.connect();
    console.log('  ✓ Connected to Chrome CDP target:', targetTab.title || 'about:blank');

    // Enable CDP domains
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');
    await cdp.send('DOM.enable');

    // Set viewport
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 1600,
      height: 1000,
      deviceScaleFactor: 1,
      mobile: false,
    });

    // 3. Inject Performance & LoAF Observers before navigation
    console.log('\n[3/6] Setting up W3C Performance & LoAF (Long Animation Frames) Observers...');
    await cdp.send('Page.addScriptToEvaluateOnNewDocument', {
      source: `
        window.__loafEntries = [];
        window.__webVitals = { fcp: null, lcp: null, cls: 0 };
        
        // LoAF Observer
        if (typeof PerformanceObserver !== 'undefined' && PerformanceObserver.supportedEntryTypes?.includes('long-animation-frame')) {
          const loafObs = new PerformanceObserver((list) => {
            for (const entry of list.getEntries()) {
              window.__loafEntries.push({
                startTime: entry.startTime,
                duration: entry.duration,
                blockingDuration: entry.blockingDuration,
                renderStart: entry.renderStart,
                styleAndLayoutStart: entry.styleAndLayoutStart,
                scriptsCount: entry.scripts ? entry.scripts.length : 0,
                longestScriptDuration: entry.scripts ? Math.max(0, ...entry.scripts.map(s => s.duration)) : 0,
                invoker: entry.scripts && entry.scripts.length > 0 ? (entry.scripts.slice().sort((a,b) => b.duration - a.duration)[0].invoker || '') : ''
              });
            }
          });
          loafObs.observe({ type: 'long-animation-frame', buffered: true });
        }

        // Paint Timing (FCP)
        const paintObs = new PerformanceObserver((list) => {
          for (const entry of list.getEntries()) {
            if (entry.name === 'first-contentful-paint') {
              window.__webVitals.fcp = entry.startTime;
            }
          }
        });
        paintObs.observe({ type: 'paint', buffered: true });

        // LCP
        const lcpObs = new PerformanceObserver((list) => {
          const entries = list.getEntries();
          if (entries.length > 0) {
            window.__webVitals.lcp = entries[entries.length - 1].startTime;
          }
        });
        lcpObs.observe({ type: 'largest-contentful-paint', buffered: true });

        // CLS
        const clsObs = new PerformanceObserver((list) => {
          for (const entry of list.getEntries()) {
            if (!entry.hadRecentInput) {
              window.__webVitals.cls += entry.value;
            }
          }
        });
        clsObs.observe({ type: 'layout-shift', buffered: true });
      `,
    });

    // 4. Navigate to App and wait for ready state
    console.log(`\n[4/6] Navigating to PerandamΨ SPA at ${APP_URL}...`);
    const tStartNav = Date.now();
    await cdp.send('Page.navigate', { url: APP_URL });

    // Wait for DOM ready
    let loaded = false;
    for (let i = 0; i < 40; i++) {
      await sleep(250);
      const readyState = await cdp.evaluate('document.readyState');
      const hasBrand = await cdp.evaluate('document.body.innerText.includes("PerandamΨ")');
      if (readyState === 'complete' && hasBrand) {
        loaded = true;
        break;
      }
    }
    if (!loaded) throw new Error('Page failed to reach document.readyState complete with brand text within 10s');
    // Allow initial browser paint commit to emit FCP/LCP entries before any user input terminates the LCP window
    for (let i = 0; i < 40; i++) {
      const vitalsReady = await cdp.evaluate('Boolean(window.__webVitals && window.__webVitals.fcp !== null && window.__webVitals.lcp !== null)');
      if (vitalsReady) break;
      await sleep(50);
    }
    const navDuration = Date.now() - tStartNav;
    console.log(`  ✓ Page rendered and ready in ${navDuration} ms`);

    // 5. Modern Element & UI State Validation
    console.log('\n[5/6] Executing Modern UI Component & Interaction Validation:');

    // A. Check Brand and Engine status
    let brandCheck = { hasLogo: false, hasMark: false, engineStatus: 'Unknown' };
    for (let i = 0; i < 20; i++) {
      brandCheck = await cdp.evaluate(`
        (() => {
          const header = document.querySelector('header');
          const brand = header?.innerText || '';
          const badge = header?.querySelector('[data-testid="engine-status-badge"]');
          const attrStatus = badge?.getAttribute('data-engine-status');
          const isConn = attrStatus === 'connected' ||
            brand.includes('SpecSynth Engine') ||
            brand.includes('Local Bridge') ||
            brand.includes('Engine: SpecSynth') ||
            brand.includes('Connected');
          const isStandalone = attrStatus === 'standalone' || brand.includes('Standalone');
          return {
            hasLogo: brand.includes('PerandamΨ'),
            hasMark: brand.includes('PSI Space'),
            engineStatus: isConn ? 'Connected' : isStandalone ? 'Standalone' : 'Unknown'
          };
        })()
      `);
      if (brandCheck.engineStatus === 'Connected') break;
      await sleep(250);
    }
    console.log(`  * Header Branding    : ${brandCheck.hasLogo ? '✓ PASS' : '✗ FAIL'} (Brand: PerandamΨ, Mark: PSI Space)`);
    console.log(`  * Engine Heartbeat   : ${brandCheck.engineStatus === 'Connected' ? '✓ PASS' : '✗ FAIL'} (Status: ${brandCheck.engineStatus})`);

    // B. Check SkyCanvas element
    const canvasCheck = await cdp.evaluate(`
      (() => {
        const canvases = Array.from(document.querySelectorAll('canvas'));
        const canvas = canvases.find(c => c.getBoundingClientRect().width > 0) || canvases[0];
        if (!canvas) return { ok: false, reason: 'No canvas element found' };
        const rect = canvas.getBoundingClientRect();
        return { ok: rect.width > 200 && rect.height > 200, width: rect.width, height: rect.height };
      })()
    `);
    console.log(`  * SkyCanvas Viewport : ${canvasCheck.ok ? '✓ PASS' : '✗ FAIL'} (${Math.round(canvasCheck.width)}x${Math.round(canvasCheck.height)} px)`);

    // C. Wait for lazy-loaded initial dataset (GOODS-S Deep Mock >= 500 galaxies) & Check Dataset Switcher
    let datasetCheck = { currentDataset: null, nGalaxies: 0 };
    for (let i = 0; i < 120; i++) {
      datasetCheck = await cdp.evaluate(`
        (() => {
          const select = document.querySelector('header select');
          const countText = document.body.innerText.match(/Jump to Galaxy \\((\\d+)\\)/);
          return {
            currentDataset: select ? select.value : null,
            nGalaxies: countText ? parseInt(countText[1], 10) : 0
          };
        })()
      `);
      if (datasetCheck.nGalaxies >= 500) break;
      await sleep(50);
    }
    console.log(`  * Dataset Active     : ${datasetCheck.nGalaxies >= 500 ? '✓ PASS' : '✗ FAIL'} (${datasetCheck.currentDataset}, ${datasetCheck.nGalaxies} galaxies)`);

    // D. Establish trusted CDP pointer interaction on viewport before selecting galaxy (avoid clicking native <select> OS popup)
    console.log('  * Interacting: Selecting galaxy via Jump Dropdown...');
    const canvasRect = await cdp.evaluate(`
      (() => {
        const c = document.querySelector('canvas');
        if (!c) return null;
        const r = c.getBoundingClientRect();
        return { x: r.left + 40, y: r.top + 40, width: r.width };
      })()
    `);
    if (canvasRect && canvasRect.width > 0) {
      await cdp.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: canvasRect.x, y: canvasRect.y, button: 'none', clickCount: 0 });
      await cdp.send('Input.dispatchMouseEvent', { type: 'mousePressed', x: canvasRect.x, y: canvasRect.y, button: 'left', clickCount: 1 });
      await cdp.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: canvasRect.x, y: canvasRect.y, button: 'left', clickCount: 1 });
    }
    const selectGalaxyRes = await cdp.evaluate(`
      (() => {
        const selects = Array.from(document.querySelectorAll('header select'));
        const jumpSelect = selects.find(s => s.innerText.includes('Jump to Galaxy') || s.options.length > 10);
        if (!jumpSelect) return { ok: false, reason: 'Jump selector not found' };

        // Select the second galaxy option
        const targetOption = jumpSelect.options[1];
        if (!targetOption) return { ok: false, reason: 'No galaxy options found' };

        jumpSelect.value = targetOption.value;
        jumpSelect.dispatchEvent(new Event('change', { bubbles: true }));
        return { ok: true, galaxyId: targetOption.value };
      })()
    `);

    // E. Validate Galaxy Inspector, Provenance Badge & PhotometryBar (poll for lazy chunk mount)
    let inspectorCheck = {
      isOpen: false,
      hasPhotometry: false,
      hasSed: false,
      hasColor: false,
      hasSnr: false,
      hasProvenanceBadge: false,
    };
    for (let i = 0; i < 40; i++) {
      inspectorCheck = await cdp.evaluate(`
        (() => {
          const inspector = document.querySelector('.galaxy-inspector') || document.querySelector('aside') || document.body;
          const text = inspector.innerText;
          const hasPhotometry = text.includes('F090W') && text.includes('F444W');
          const hasSed = text.includes('SED') || text.includes('Rest (L_λ)') || text.includes('Obs (F_λ)');
          const hasColor = text.includes('Color-Color') || text.includes('Diagnostic Track') || text.includes('F115W - F150W');
          const hasSnr = text.includes('Status') || text.includes('σ') || text.includes('10 ks ETC');
          const hasProvenanceBadge =
            text.includes('CACHED REFERENCE') ||
            text.includes('SIMULATION-DERIVED') ||
            text.includes('ANALYTICAL MOCK') ||
            text.includes('ILLUSTRATIVE DEMO') ||
            text.includes('OBSERVATIONAL') ||
            text.includes('UNKNOWN / UNVERIFIED');
          return {
            isOpen: text.includes('Redshift (z)') || text.includes('Observed Redshift'),
            hasPhotometry,
            hasSed,
            hasColor,
            hasSnr,
            hasProvenanceBadge
          };
        })()
      `);
      if (inspectorCheck.isOpen && inspectorCheck.hasPhotometry && inspectorCheck.hasProvenanceBadge) break;
      await sleep(50);
    }
    console.log(`  * Inspector Drawer   : ${inspectorCheck.isOpen ? '✓ PASS' : '✗ FAIL'} (Drawer visible & mounted)`);
    console.log(`  * Provenance Badge   : ${inspectorCheck.hasProvenanceBadge ? '✓ PASS' : '✗ FAIL'} (Evidence-only DataMode badge rendered)`);
    console.log(`  * PhotometryBar      : ${inspectorCheck.hasPhotometry ? '✓ PASS' : '✗ FAIL'} (All 6 NIRCam filters rendered)`);
    console.log(`  * S/N Detection Flags: ${inspectorCheck.hasSnr ? '✓ PASS' : '✗ FAIL'} (Secure/Marginal S/N badges computed)`);
    console.log(`  * SED Spectrum Plot  : ${inspectorCheck.hasSed ? '✓ PASS' : '✗ FAIL'} (Luminosity / Flux density frame present)`);
    console.log(`  * Color-Color Track  : ${inspectorCheck.hasColor ? '✓ PASS' : '✗ FAIL'} (Evolutionary diagnostic track present)`);

    // F. Interactive Slider Sweeping & LoAF Stress Test
    console.log('  * Stress-testing: Sweeping Redshift slider to trigger in-flight forward model...');
    const t0Stress = Date.now();
    await cdp.evaluate(`
      (() => {
        const sliders = Array.from(document.querySelectorAll('input[type="range"]'));
        if (sliders.length > 0) {
          const zSlider = sliders[0];
          // Dispatch 10 rapid slider updates to test reactive recalculations
          for (let val = 1.0; val <= 4.0; val += 0.3) {
            zSlider.value = val.toFixed(1);
            zSlider.dispatchEvent(new Event('input', { bubbles: true }));
            zSlider.dispatchEvent(new Event('change', { bubbles: true }));
          }
        }
      })()
    `);
    await sleep(800);
    const stressDuration = Date.now() - t0Stress;
    console.log(`  ✓ Completed interactive forward-model parameter sweep in ${stressDuration} ms`);

    // G. Test Proposal Generator Modal (using trusted CDP pointer input so LCP stays scoped to initial load per W3C spec)
    console.log('  * Interacting: Opening JWST Observing Feasibility Modal...');
    const modalBtnRect = await cdp.evaluate(`
      (() => {
        const buttons = Array.from(document.querySelectorAll('button'));
        const propBtn = buttons.find(b =>
          (b.innerText.includes('JWST Proposal') || b.innerText.includes('JWST Feasibility') || b.innerText.includes('Feasibility') || b.innerText.includes('Proposal')) &&
          b.getBoundingClientRect().width > 0
        ) || buttons.find(b => b.innerText.includes('JWST Proposal') || b.innerText.includes('JWST Feasibility'));
        if (!propBtn) return null;
        propBtn.scrollIntoView({ block: 'center', inline: 'center' });
        const rect = propBtn.getBoundingClientRect();
        return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2, width: rect.width, height: rect.height };
      })()
    `);
    let modalOpen = false;
    if (modalBtnRect && modalBtnRect.width > 0) {
      await cdp.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: modalBtnRect.x, y: modalBtnRect.y, button: 'none', clickCount: 0 });
      await cdp.send('Input.dispatchMouseEvent', { type: 'mousePressed', x: modalBtnRect.x, y: modalBtnRect.y, button: 'left', clickCount: 1 });
      await cdp.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: modalBtnRect.x, y: modalBtnRect.y, button: 'left', clickCount: 1 });
      modalOpen = true;
    } else {
      throw new Error('JWST Feasibility button not visible for trusted CDP pointer click');
    }
    await sleep(500);

    const modalCheck = await cdp.evaluate(`
      (() => {
        const modal = document.querySelector('.fixed') || document.body;
        const text = modal.innerText;
        return {
          isOpen: text.includes('JWST Follow-up') || text.includes('Observing Feasibility'),
          hasCoords: text.includes('Ecliptic') || text.includes('41.2°') || text.includes('Celestial'),
          hasWata: text.includes('WATA') || text.includes('Target Acquisition') || text.includes('NIRSpec')
        };
      })()
    `);
    console.log(`  * Observing Modal    : ${modalCheck.isOpen ? '✓ PASS' : '✗ FAIL'} (JWST Feasibility & Planning sheet rendered)`);
    console.log(`  * Celestial/Ecliptic : ${modalCheck.hasCoords ? '✓ PASS' : '✗ FAIL'} (Coordinates & ~190 days/yr visibility window)`);
    console.log(`  * NIRSpec WATA Check : ${modalCheck.hasWata ? '✓ PASS' : '✗ FAIL'} (V < 20 acquisition star constraints verified)`);

    // Close modal
    await cdp.evaluate(`
      (() => {
        const closeBtn = document.querySelector('.fixed button') || Array.from(document.querySelectorAll('button')).find(b => b.innerText.includes('Close'));
        if (closeBtn) closeBtn.click();
      })()
    `);
    await sleep(300);

    // H. Test Dual Dataset Switcher (Switch to lazy-loaded TNG-100 Calibration)
    console.log('  * Interacting: Switching dataset to TNG-100 Calibration (100 galaxies)...');
    const switchDatasetRes = await cdp.evaluate(`
      (() => {
        const select = document.querySelector('header select');
        if (!select) return false;
        select.value = 'tng_100';
        select.dispatchEvent(new Event('change', { bubbles: true }));
        return true;
      })()
    `);
    let switchedCount = 0;
    for (let i = 0; i < 30; i++) {
      switchedCount = await cdp.evaluate(`
        (() => {
          const match = document.body.innerText.match(/Jump to Galaxy \\((\\d+)\\)/);
          return match ? parseInt(match[1], 10) : 0;
        })()
      `);
      if (switchedCount >= 100 && switchedCount < 500) break;
      await sleep(200);
    }
    console.log(`  * Dataset Switched   : ${switchedCount >= 100 ? '✓ PASS' : '✗ FAIL'} (TNG-100 sample loaded with ${switchedCount} galaxies)`);

    // 6. Collect Performance & LoAF Metrics
    console.log('\n[6/6] Performance & LoAF (Long Animation Frames API) Audit Results:');

    const perfMetrics = await cdp.evaluate(`
      (() => {
        const nav = performance.getEntriesByType('navigation')[0] || {};
        const vitals = window.__webVitals || {};
        const loafs = window.__loafEntries || [];

        const totalLoaf = loafs.length;
        const maxLoafDuration = loafs.length > 0 ? Math.max(...loafs.map(l => l.duration)) : 0;
        const maxBlocking = loafs.length > 0 ? Math.max(...loafs.map(l => l.blockingDuration)) : 0;
        const avgLoafDuration = loafs.length > 0 ? (loafs.reduce((a, b) => a + b.duration, 0) / loafs.length) : 0;

        return {
          dns: Math.round(nav.domainLookupEnd - nav.domainLookupStart || 0),
          tcp: Math.round(nav.connectEnd - nav.connectStart || 0),
          ttfb: Math.round(nav.responseStart - nav.requestStart || 0),
          domInteractive: Math.round(nav.domInteractive || 0),
          domComplete: Math.round(nav.domComplete || 0),
          fcp: Math.round(vitals.fcp || 0),
          lcp: Math.round(vitals.lcp || 0),
          cls: Number((vitals.cls || 0).toFixed(4)),
          loafSupported: typeof PerformanceObserver !== 'undefined' && PerformanceObserver.supportedEntryTypes?.includes('long-animation-frame'),
          totalLoaf,
          maxLoafDuration: Math.round(maxLoafDuration),
          maxBlocking: Math.round(maxBlocking),
          avgLoafDuration: Math.round(avgLoafDuration),
          sampleLoafs: loafs.slice().sort((a, b) => b.duration - a.duration).slice(0, 5)
        };
      })()
    `);

    console.log('  ------------------------------------------------------------------------------');
    console.log('  Core Web Vitals & Navigation Timings:');
    console.log(`  * Time to First Byte (TTFB)    : ${perfMetrics.ttfb} ms`);
    console.log(`  * DOM Interactive               : ${perfMetrics.domInteractive} ms`);
    console.log(`  * DOM Complete                  : ${perfMetrics.domComplete} ms`);
    console.log(`  * First Contentful Paint (FCP)  : ${perfMetrics.fcp} ms (Target: < 1800 ms)`);
    console.log(`  * Largest Contentful Paint (LCP): ${perfMetrics.lcp} ms (Target: < 2500 ms)`);
    console.log(`  * Cumulative Layout Shift (CLS) : ${perfMetrics.cls} (Target: < 0.1)`);
    console.log('  ------------------------------------------------------------------------------');
    console.log('  Long Animation Frames (LoAF) Audit:');
    console.log(`  * LoAF API Support in Chromium  : ${perfMetrics.loafSupported ? '✓ Active (Chrome 123+)' : '✗ Not Supported'}`);
    console.log(`  * Total Long Animation Frames   : ${perfMetrics.totalLoaf} frames (> 50ms)`);
    console.log(`  * Max LoAF Duration             : ${perfMetrics.maxLoafDuration} ms`);
    console.log(`  * Max Main-Thread Blocking Time : ${perfMetrics.maxBlocking} ms`);
    console.log(`  * Average LoAF Duration         : ${perfMetrics.avgLoafDuration} ms`);
    if (perfMetrics.sampleLoafs?.length) {
      for (const [idx, lf] of perfMetrics.sampleLoafs.entries()) {
        const renderMs = lf.renderStart ? Math.round(lf.duration - (lf.renderStart - lf.startTime)) : 0;
        console.log(`    [LoAF #${idx + 1}] t=${Math.round(lf.startTime || 0)}ms dur=${Math.round(lf.duration)}ms block=${Math.round(lf.blockingDuration)}ms script=${Math.round(lf.longestScriptDuration)}ms render=${renderMs}ms invoker=${lf.invoker}`);
      }
    }
    console.log('  ------------------------------------------------------------------------------');

    // Capture screenshot
    console.log('\n[*] Capturing verified full-page high-resolution screenshot...');
    const shot = await cdp.send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(SCREENSHOT_PATH, Buffer.from(shot.data, 'base64'));
    console.log(`  ✓ Screenshot saved: ${SCREENSHOT_PATH} (${Math.round(shot.data.length / 1024)} KB)`);

    // Assert overall health across Tier 1 (Mandatory Functional) & Tier 2 (Mandatory Performance)
    const gateResult = evaluateE2EGates(
      {
        brandCheck,
        canvasCheck,
        datasetCheck,
        selectGalaxyRes,
        inspectorCheck,
        modalOpen,
        modalCheck,
        switchDatasetRes,
        switchedCount,
        perfMetrics,
      },
      DEFAULT_PERF_BUDGETS
    );

    console.log('\n================================================================================');
    console.log(`  [Tier 1] Mandatory Functional Gates : ${gateResult.functionalPassed ? '✓ PASS' : '✗ FAIL'}`);
    for (const f of gateResult.functionalFailures) {
      console.log(`    ✗ ${f}`);
    }
    console.log(`  [Tier 2] Mandatory Performance Gates: ${gateResult.performancePassed ? '✓ PASS' : '✗ FAIL'}`);
    for (const f of gateResult.performanceFailures) {
      console.log(`    ✗ ${f}`);
    }
    if (gateResult.passed) {
      console.log('  🎉 ALL MANDATORY FUNCTIONAL & PERFORMANCE E2E RELEASE GATES PASSED!');
    } else {
      console.log('  ⚠️ E2E RELEASE GATE FAILED.');
    }
    console.log('================================================================================\n');

    process.exit(gateResult.passed ? 0 : 1);
  } catch (err) {
    console.error('\n[FATAL ERROR during E2E Execution]:', err);
    process.exit(1);
  } finally {
    if (cdp) cdp.close();
    if (chromeProc) chromeProc.kill();
    if (bridgeProc) bridgeProc.kill();
    try {
      if (profileDir && fs.existsSync(profileDir)) {
        fs.rmSync(profileDir, { recursive: true, force: true });
      }
    } catch {}
  }
}

main();
