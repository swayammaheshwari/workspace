// Starts the things the chat depends on (Ollama and the ngrok tunnel) and stops them on exit.
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

const children = [];
let stopping = false;

function stopAll() {
  stopping = true;
  for (const child of children) child.kill('SIGTERM');
}
for (const signal of ['SIGINT', 'SIGTERM', 'SIGHUP']) {
  process.on(signal, () => {
    stopAll();
    process.exit(0);
  });
}
process.on('exit', stopAll);

// Apps launched outside a terminal may not have these folders on PATH.
function findBin(name, fallbacks) {
  const onPath = (process.env.PATH || '').split(path.delimiter).map((d) => path.join(d, name));
  return [...onPath, ...fallbacks].find((p) => fs.existsSync(p)) || name;
}

async function isUp(url) {
  try {
    const res = await fetch(`${url}/api/version`, { signal: AbortSignal.timeout(2000) });
    return res.ok;
  } catch {
    return false;
  }
}

async function ensureOllama(url) {
  if (await isUp(url)) {
    console.log(`Ollama: already running at ${url}, using it.`);
    return { startedByUs: false };
  }
  const bin = process.env.OLLAMA_BIN || findBin('ollama', ['/usr/local/bin/ollama', '/opt/homebrew/bin/ollama', '/Applications/Ollama.app/Contents/Resources/ollama']);
  const logFile = path.join(__dirname, 'ollama.log');
  const log = fs.openSync(logFile, 'a');
  const child = spawn(bin, ['serve'], {
    env: { ...process.env, OLLAMA_HOST: new URL(url).host },
    stdio: ['ignore', log, log],
  });
  children.push(child);
  let failed = null;
  child.on('error', (err) => (failed = err.message));
  child.on('exit', (code) => {
    failed = `exited with code ${code}`;
    if (!stopping) console.error(`Ollama stopped (code ${code}). See ${logFile}`);
  });

  for (let i = 0; i < 60 && !failed; i++) {
    if (await isUp(url)) {
      console.log(`Ollama: started at ${url}. It stops when this app stops.`);
      return { startedByUs: true };
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  console.error(`Could not start Ollama: ${failed || 'no response after 30s'}. See ${logFile}`);
  return { startedByUs: false };
}

// Opens a public https URL for the given local port and calls onUrl with it.
function startTunnel(port, fixedUrl, onUrl) {
  const bin = process.env.NGROK_BIN || findBin('ngrok', ['/opt/homebrew/bin/ngrok', '/usr/local/bin/ngrok']);
  const args = ['http', `127.0.0.1:${port}`, '--log=stdout', '--log-format=json', '--inspect=false'];
  if (fixedUrl) args.push(`--url=${fixedUrl}`);
  const child = spawn(bin, args, { stdio: ['ignore', 'pipe', 'pipe'] });
  children.push(child);

  let buffer = '';
  let lastError = '';
  child.stdout.on('data', (data) => {
    buffer += data;
    const lines = buffer.split('\n');
    buffer = lines.pop();
    for (const line of lines) {
      let entry;
      try { entry = JSON.parse(line); } catch { continue; }
      if (entry.msg === 'started tunnel' && entry.url) onUrl(entry.url);
      if (entry.err && entry.err !== '<nil>') lastError = entry.err;
    }
  });
  child.stderr.on('data', (data) => (lastError = String(data).trim()));
  child.on('error', (err) => console.error(`ngrok did not start: ${err.message}`));
  child.on('exit', (code) => {
    onUrl(null);
    if (!stopping) console.error(`ngrok stopped (code ${code}). ${lastError}`);
  });
}

module.exports = { ensureOllama, startTunnel, isUp };
