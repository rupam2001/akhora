const { app, BrowserWindow, dialog, nativeTheme, session, shell, systemPreferences } = require('electron');
const { spawn } = require('node:child_process');
const { randomBytes } = require('node:crypto');
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');

const TOKEN_HEADER = 'x-akhora-token';
const token = randomBytes(32).toString('hex');
let backend;
let origin;
let quitting = false;

const repo = path.join(__dirname, '..', '..');
const bundled = (...parts) => path.join(process.resourcesPath, ...parts);
const files = app.isPackaged
  ? {
      python: bundled('python', 'bin', 'python3.11'),
      backend: bundled('backend'),
      frontend: bundled('frontend'),
      assets: bundled('assets'),
      models: bundled('models.yaml'),
    }
  : {
      python: path.join(repo, 'backend', '.venv', 'bin', 'python'),
      backend: path.join(repo, 'backend'),
      frontend: path.join(repo, 'frontend', 'dist'),
      assets: path.join(repo, 'backend', '.assets'),
      models: path.join(repo, 'models.yaml'),
    };

function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      server.close(() => resolve(port));
    });
  });
}

async function startBackend() {
  const port = await freePort();
  origin = `http://127.0.0.1:${port}`;
  const logFolder = app.getPath('logs');
  fs.mkdirSync(logFolder, { recursive: true });
  const log = fs.openSync(path.join(logFolder, 'backend.log'), 'w');

  // A clean environment: the user's own Python settings must not reach the bundled one.
  const { HOME, USER, TMPDIR, LANG } = process.env;
  backend = spawn(files.python, ['-m', 'app.main'], {
    cwd: files.backend,
    stdio: ['pipe', log, log],
    env: {
      HOME,
      USER,
      TMPDIR,
      LANG: LANG ?? 'en_US.UTF-8',
      PATH: '/usr/bin:/bin:/usr/sbin:/sbin',
      PYTHONNOUSERSITE: '1',
      PYTHONDONTWRITEBYTECODE: '1',
      HF_HUB_DISABLE_TELEMETRY: '1',
      HF_HUB_DISABLE_XET: '1',
      HF_HUB_DOWNLOAD_TIMEOUT: '30',
      HF_HUB_DISABLE_PROGRESS_BARS: '1',
      AKHORA_TOKEN: token,
      AKHORA_PORT: String(port),
      AKHORA_PARENT_STDIN: '1',
      AKHORA_FRONTEND: files.frontend,
      AKHORA_ASSETS: files.assets,
      AKHORA_MODELS_FILE: files.models,
      AKHORA_DATA: app.getPath('userData'),
    },
  });
  backend.once('exit', () => {
    if (quitting) return;
    dialog.showErrorBox('Akhora stopped working', `Open Akhora again. If this keeps happening, see ${logFolder}/backend.log`);
    app.quit();
  });

  for (let tries = 0; tries < 300; tries++) {
    try {
      const response = await fetch(`${origin}/api/scenes`, { headers: { [TOKEN_HEADER]: token } });
      if (response.ok) return;
    } catch {
      // not listening yet
    }
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error('The backend did not answer within a minute.');
}

function secureSession() {
  // The page never sees the token; it is added to its requests here.
  const filter = { urls: [`${origin}/*`, `${origin.replace('http', 'ws')}/*`] };
  session.defaultSession.webRequest.onBeforeSendHeaders(filter, ({ requestHeaders }, callback) =>
    callback({ requestHeaders: { ...requestHeaders, [TOKEN_HEADER]: token } }),
  );
  session.defaultSession.setPermissionCheckHandler((_, permission, from) => permission === 'media' && from.startsWith(origin));
  session.defaultSession.setPermissionRequestHandler(async (contents, permission, callback, { mediaTypes = [] }) => {
    const wanted = permission === 'media' && contents.getURL().startsWith(origin) && !mediaTypes.includes('video');
    callback(wanted && (await systemPreferences.askForMediaAccess('microphone')));
  });
}

function openWindow() {
  const window = new BrowserWindow({
    width: 1280,
    height: 820,
    minWidth: 560,
    minHeight: 520,
    backgroundColor: nativeTheme.shouldUseDarkColors ? '#171717' : '#ffffff',
    webPreferences: { sandbox: true, contextIsolation: true, nodeIntegration: false },
  });
  window.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith('https://')) shell.openExternal(url);
    return { action: 'deny' };
  });
  window.webContents.on('will-navigate', (event, url) => {
    if (!origin || !url.startsWith(origin)) event.preventDefault();
  });
  window.loadFile(path.join(__dirname, 'loading.html'));
  return window;
}

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('second-instance', () => {
    const [window] = BrowserWindow.getAllWindows();
    if (window?.isMinimized()) window.restore();
    window?.focus();
  });
  app.whenReady().then(async () => {
    const window = openWindow();
    try {
      await startBackend();
    } catch (error) {
      if (!quitting) dialog.showErrorBox('Akhora couldn’t start', error.message);
      return app.quit();
    }
    if (quitting || window.isDestroyed()) return;
    secureSession();
    window.loadURL(origin);
  });
  // One window, and closing it frees several GB of memory.
  app.on('window-all-closed', () => app.quit());
  app.on('before-quit', (event) => {
    if (quitting || !backend || backend.exitCode !== null) return;
    quitting = true;
    event.preventDefault();
    const force = setTimeout(() => backend.kill('SIGKILL'), 8000);
    backend.removeAllListeners('exit');
    backend.once('exit', () => {
      clearTimeout(force);
      app.quit();
    });
    backend.kill('SIGTERM');
  });
}
