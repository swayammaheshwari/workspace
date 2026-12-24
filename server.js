const http = require('http');
const crypto = require('crypto');
const readline = require('readline');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

const PORT = process.env.PORT || 8080;
const ROOT = __dirname;
const CURLS_DIR = path.join(ROOT, '.curls');

// ---------- .env (re-read on every request so edits apply without restart) ----------
function loadEnv() {
  const env = {};
  let text = '';
  try { text = fs.readFileSync(path.join(ROOT, '.env'), 'utf8'); } catch { return env; }
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line || line.startsWith('#')) continue;
    const m = line.match(/^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$/);
    if (!m) continue;
    let v = m[2].trim();
    if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) v = v.slice(1, -1);
    env[m[1]] = v;
  }
  return env;
}

// ---------- curl parsing ----------
// Chrome's "Copy as cURL (cmd)" on Windows escapes with ^ instead of \
function isCmdCurl(src) {
  return /^\s*curl(?:\.exe)?\s/im.test(src)
    && (/^\s*curl(?:\.exe)?\s+\^"/im.test(src) || /\s--?[A-Za-z][\w-]*\s+\^"/.test(src) || /["\w]\s*\^\r?\n\s*-/.test(src));
}

// Undo cmd.exe escaping: ^x is a literal x, ^ + newline continues the line, and ^ is literal inside plain "..."
// (unless ^" is used too: then any plain quote is a hand edit, so ^ is an escape everywhere)
function uncaret(src) {
  src = src.replace(/\r\n/g, '\n');
  const plainQuotes = !src.includes('^"');
  let out = '', quoted = false;
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (c === '^' && !quoted) {
      if (src[i + 1] === '\n') i++;
      if (i + 1 < src.length) out += src[++i];
    } else {
      if (c === '"' && plainQuotes) quoted = !quoted;
      out += c;
    }
  }
  return out;
}

function tokenize(src) {
  src = src.replace(/\\\r?\n/g, ' ');
  const tokens = [];
  let cur = '', has = false, q = null;
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (q === "'") {
      if (c === "'") q = null; else cur += c;
    } else if (q === '"') {
      if (c === '"') q = null;
      else if (c === '\\' && i + 1 < src.length && '"\\$`'.includes(src[i + 1])) cur += src[++i];
      else cur += c;
    } else if (c === "'" || c === '"') { q = c; has = true; }
    else if (/\s/.test(c)) { if (has || cur) { tokens.push(cur); cur = ''; has = false; } }
    else if (c === '\\' && i + 1 < src.length) { cur += src[++i]; has = true; }
    else { cur += c; has = true; }
  }
  if (has || cur) tokens.push(cur);
  return tokens;
}

function parseCurl(src) {
  src = src.split(/\r?\n/).filter(l => !l.trim().startsWith('#')).join('\n');
  const t = tokenize(isCmdCurl(src) ? uncaret(src) : src);
  const r = { method: null, url: '', headers: [], body: null };
  let i = /^curl(\.exe)?$/i.test(t[0] || '') ? 1 : 0;
  for (; i < t.length; i++) {
    const a = t[i];
    if (a === '--url') r.url = t[++i];
    else if (a === '-X' || a === '--request') r.method = (t[++i] || '').toUpperCase();
    else if (a === '-H' || a === '--header') {
      const h = t[++i] || '';
      const idx = h.indexOf(':');
      if (idx > 0) r.headers.push({ name: h.slice(0, idx).trim(), value: h.slice(idx + 1).trim() });
    } else if (['-d', '--data', '--data-raw', '--data-binary', '--data-ascii'].includes(a)) r.body = t[++i];
    else if (a === '-I' || a === '--head') r.method = 'HEAD';
    else if (a === '-u' || a === '--user') {
      r.headers.push({ name: 'Authorization', value: 'Basic ' + Buffer.from(t[++i] || '').toString('base64') });
    } else if (['-A', '--user-agent'].includes(a)) r.headers.push({ name: 'User-Agent', value: t[++i] });
    else if (['-e', '--referer'].includes(a)) r.headers.push({ name: 'Referer', value: t[++i] });
    else if (['-b', '--cookie'].includes(a)) r.headers.push({ name: 'Cookie', value: t[++i] });
    else if (a.startsWith('-')) { /* ignore other flags (-s, -L, --compressed, ...) */ }
    else if (!r.url) r.url = a;
  }
  if (!r.method) r.method = r.body != null ? 'POST' : 'GET';
  return r;
}

const ENV_RE = /^\s*\$?\{?\s*process\.env\.([A-Za-z_][A-Za-z0-9_]*)\s*\}?\s*$/;
// also supports $NAME / ${NAME} written in a curl header
const SHELL_RE = /^\s*\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?\s*$/;

function envRef(value) {
  const m = value.match(ENV_RE) || value.match(SHELL_RE);
  return m ? m[1] : null;
}

function describe(file) {
  const env = loadEnv();
  const src = fs.readFileSync(path.join(CURLS_DIR, file), 'utf8');
  const c = parseCurl(src);
  return {
    file,
    name: file.replace(/\.sh$/, ''),
    method: c.method,
    url: c.url,
    body: c.body,
    headers: c.headers.map(h => {
      const ref = envRef(h.value);
      return ref
        ? { name: h.name, value: env[ref] || '', fromEnv: ref, missing: !env[ref] }
        : { name: h.name, value: h.value, fromEnv: null };
    }),
  };
}

function listCurls() {
  if (!fs.existsSync(CURLS_DIR)) return [];
  return fs.readdirSync(CURLS_DIR).filter(f => f.endsWith('.sh')).sort().map(f => {
    try { return describe(f); } catch (e) { return { file: f, name: f, error: e.message }; }
  });
}

// ---------- add / delete ----------
function safeName(name) {
  return String(name || '').trim().replace(/\.sh$/i, '').replace(/[^A-Za-z0-9._ -]+/g, '-').replace(/^[.\s-]+/, '').slice(0, 80).trim();
}

function addCurl({ name, curl }) {
  const base = safeName(name);
  if (!base) return [400, { error: 'A name is required.' }];
  const text = String(curl || '').trim();
  if (!text) return [400, { error: 'Paste a curl command.' }];
  if (!parseCurl(text).url) return [400, { error: 'Could not find a URL in that curl command.' }];
  fs.mkdirSync(CURLS_DIR, { recursive: true });
  const file = base + '.sh';
  const full = path.join(CURLS_DIR, file);
  if (fs.existsSync(full)) return [409, { error: `"${base}" already exists. Pick another name or delete it first.` }];
  fs.writeFileSync(full, text + '\n');
  return [200, { ok: true, file }];
}

function deleteCurl(file) {
  const safe = path.basename(file || '');
  if (!safe.endsWith('.sh')) return [400, { error: 'Invalid file.' }];
  const full = path.join(CURLS_DIR, safe);
  if (!fs.existsSync(full)) return [404, { error: 'Not found.' }];
  fs.unlinkSync(full);
  return [200, { ok: true }];
}

// ---------- edit .env ----------
const HIDDEN_ENV = ['DASHBOARD_PASSWORD', 'NGROK_DOMAIN']; // never listed or changed from the dashboard

// Everything in .env, plus names a curl uses that .env doesn't have yet. Values are never sent.
function listEnv() {
  const env = loadEnv(), usedBy = {};
  for (const c of listCurls()) for (const h of c.headers || []) {
    if (h.fromEnv) (usedBy[h.fromEnv] ||= new Set()).add(c.name);
  }
  return [...new Set([...Object.keys(env), ...Object.keys(usedBy)])]
    .filter(name => !HIDDEN_ENV.includes(name))
    .map(name => ({ name, set: !!env[name], usedBy: [...(usedBy[name] || [])] }));
}

function setEnv({ name, value }) {
  if (!listEnv().some(e => e.name === name)) return [400, { error: 'That value cannot be changed here.' }];
  const v = String(value ?? '').trim();
  if (!v) return [400, { error: 'Enter a new value.' }];
  if (/[\r\n\0]/.test(v)) return [400, { error: 'The value must be a single line.' }];
  const q = /^[\w.\-+\/=:@%,~]+$/.test(v) ? '' : v.includes("'") ? '"' : "'";
  const full = path.join(ROOT, '.env');
  let text = '';
  try { text = fs.readFileSync(full, 'utf8'); } catch (e) { if (e.code !== 'ENOENT') throw e; }
  const eol = text.includes('\r\n') ? '\r\n' : '\n';
  const lines = text.split(/\r?\n/);
  // change only this line; the last one wins, as in loadEnv
  const at = lines.findLastIndex(l => new RegExp(`^\\s*(?:export\\s+)?${name}\\s*=`).test(l));
  if (at >= 0) lines[at] = lines[at].slice(0, lines[at].indexOf('=') + 1) + q + v + q;
  else {
    if (lines.at(-1) === '') lines.pop();
    lines.push(`${name}=${q}${v}${q}`, '');
  }
  // write a new file and swap it in, so a crash can't leave .env half written
  const tmp = full + '.tmp';
  fs.writeFileSync(tmp, lines.join(eol), { mode: 0o600 });
  fs.renameSync(tmp, full);
  return [200, { ok: true }];
}

// ---------- run ----------
async function run({ file, headers = [], body, url }) {
  const safe = path.basename(file || '');
  const meta = describe(safe);
  const env = loadEnv();
  const h = {};
  // header values the user typed win; otherwise fall back to .env for env-backed headers
  for (const sent of headers) {
    const orig = meta.headers.find(x => x.name === sent.name);
    let v = sent.value;
    if ((v === '' || v == null) && orig && orig.fromEnv) v = env[orig.fromEnv] || '';
    const ref = envRef(v || '');
    if (ref) v = env[ref] || '';
    if (v !== '') h[sent.name] = v;
  }
  const method = meta.method;
  const init = { method, headers: h };
  const b = body != null ? body : meta.body;
  if (b != null && b !== '' && !['GET', 'HEAD'].includes(method)) init.body = b;
  const target = url || meta.url;
  const t0 = Date.now();
  try {
    const res = await fetch(target, init);
    const text = await res.text();
    return {
      ok: res.ok, status: res.status, statusText: res.statusText, ms: Date.now() - t0,
      headers: Object.fromEntries(res.headers), body: text,
    };
  } catch (e) {
    return { ok: false, status: 0, statusText: 'Request failed', ms: Date.now() - t0, body: String(e.cause || e.message) };
  }
}

// ---------- login ----------
const SESSION_MS = 7 * 24 * 60 * 60 * 1000;
const MAX_FAILS = 10, FAIL_WINDOW_MS = 15 * 60 * 1000;
const sessions = new Map(); // session id -> { expires, pw }; kept in memory, so a restart logs everyone out
let fails = [];

const sha = s => crypto.createHash('sha256').update(String(s)).digest();
// null when no password is set: nobody can log in then
function passwordHash() {
  const pw = loadEnv().DASHBOARD_PASSWORD;
  return pw ? sha(pw) : null;
}

function sessionId(req) {
  const m = (req.headers.cookie || '').match(/(?:^|;\s*)curl_dash=([a-f0-9]{64})(?:;|$)/);
  return m ? m[1] : null;
}

function loggedIn(req) {
  const id = sessionId(req), s = id && sessions.get(id), pw = passwordHash();
  if (!s) return false;
  // changing the password in .env ends existing sessions
  if (!pw || s.expires < Date.now() || !crypto.timingSafeEqual(s.pw, pw)) { sessions.delete(id); return false; }
  return true;
}

function cookie(req, id, maxAge) {
  const secure = req.headers['x-forwarded-proto'] === 'https' ? '; Secure' : '';
  return `curl_dash=${id}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${maxAge}${secure}`;
}

function login(req, res, password) {
  const now = Date.now(), pw = passwordHash();
  // counted across all visitors, because a visitor's address can be faked
  fails = fails.filter(t => now - t < FAIL_WINDOW_MS);
  if (fails.length >= MAX_FAILS) return send(res, 429, { error: 'Too many wrong passwords. Try again in 15 minutes.' });
  if (!pw || !crypto.timingSafeEqual(sha(password ?? ''), pw)) {
    fails.push(now);
    return send(res, 401, { error: 'Wrong password.' });
  }
  fails = [];
  for (const [id, s] of sessions) if (s.expires < now) sessions.delete(id);
  const id = crypto.randomBytes(32).toString('hex');
  sessions.set(id, { expires: now + SESSION_MS, pw });
  res.setHeader('Set-Cookie', cookie(req, id, SESSION_MS / 1000));
  send(res, 200, { ok: true });
}

// ---------- ngrok ----------
function startNgrok() {
  const domain = (loadEnv().NGROK_DOMAIN || '').replace(/^https?:\/\//, '').replace(/\/+$/, '');
  // inspect=false: ngrok's local inspector would otherwise keep passwords and tokens
  const args = ['http', `127.0.0.1:${PORT}`, '--log=stdout', '--log-format=json', '--inspect=false'];
  if (domain) args.push(`--url=https://${domain}`);
  const child = spawn('ngrok', args, { stdio: ['ignore', 'pipe', 'ignore'] });
  let lastError = '';
  readline.createInterface({ input: child.stdout }).on('line', line => {
    let l; try { l = JSON.parse(line); } catch { return; }
    if (l.msg === 'started tunnel' && l.url) console.log(`Public URL:     ${l.url}`);
    else if (['eror', 'crit'].includes(l.lvl) && l.err && l.err !== '<nil>' && l.err !== lastError) {
      lastError = l.err; // ngrok logs the same error several times
      console.error(`ngrok: ${l.err.trim()}`);
    }
  });
  child.on('error', e => console.error(e.code === 'ENOENT' ? 'ngrok is not installed, so there is no public URL.' : `ngrok: ${e.message}`));
  child.on('exit', code => console.error(`ngrok stopped (code ${code}). The dashboard still works on this computer.`));
  process.on('exit', () => child.kill());
  for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(sig, () => process.exit(0));
}

// ---------- keep awake (macOS) ----------
function keepAwake() {
  if (process.platform !== 'darwin') return;
  // -i/-m/-s: no idle, disk or (on power) system sleep; the screen may still turn off. -w: ends when this server ends
  const child = spawn('caffeinate', ['-ims', '-w', String(process.pid)], { stdio: 'ignore' });
  child.on('spawn', () => console.log('Keeping this Mac awake while the server runs.'));
  child.on('error', e => console.error(`Could not keep this Mac awake: ${e.message}`));
}

// ---------- http ----------
function send(res, code, data, type = 'application/json') {
  res.writeHead(code, { 'Content-Type': type });
  res.end(typeof data === 'string' || Buffer.isBuffer(data) ? data : JSON.stringify(data));
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let d = '';
    req.on('data', c => { d += c; if (d.length > 5e6) req.destroy(); });
    req.on('end', () => resolve(d));
    req.on('error', reject);
  });
}

if (!passwordHash()) {
  console.error('Set DASHBOARD_PASSWORD in .env first. The dashboard will not start without a password.');
  process.exit(1);
}

http.createServer(async (req, res) => {
  try {
    const pathname = new URL(req.url, 'http://x').pathname;
    res.setHeader('Cache-Control', 'no-store');
    if (req.method === 'POST' && pathname === '/api/login') {
      return login(req, res, JSON.parse((await readBody(req)) || '{}').password);
    }
    if (!loggedIn(req)) {
      if (pathname.startsWith('/api/')) return send(res, 401, { error: 'Log in first.' });
      return send(res, 200, fs.readFileSync(path.join(ROOT, 'login.html')), 'text/html; charset=utf-8');
    }
    if (req.method === 'POST' && pathname === '/api/logout') {
      sessions.delete(sessionId(req));
      res.setHeader('Set-Cookie', cookie(req, '', 0));
      return send(res, 200, { ok: true });
    }
    if (req.method === 'GET' && (pathname === '/' || pathname === '/index.html')) {
      return send(res, 200, fs.readFileSync(path.join(ROOT, 'index.html')), 'text/html; charset=utf-8');
    }
    if (req.method === 'GET' && pathname === '/api/curls') return send(res, 200, listCurls());
    if (req.method === 'POST' && pathname === '/api/curls') {
      const [code, data] = addCurl(JSON.parse((await readBody(req)) || '{}'));
      return send(res, code, data);
    }
    if (req.method === 'DELETE' && pathname === '/api/curls') {
      const [code, data] = deleteCurl(new URL(req.url, 'http://x').searchParams.get('file'));
      return send(res, code, data);
    }
    if (req.method === 'GET' && pathname === '/api/env') return send(res, 200, listEnv());
    if (req.method === 'PUT' && pathname === '/api/env') {
      const [code, data] = setEnv(JSON.parse((await readBody(req)) || '{}'));
      return send(res, code, data);
    }
    if (req.method === 'POST' && pathname === '/api/run') {
      return send(res, 200, await run(JSON.parse((await readBody(req)) || '{}')));
    }
    send(res, 404, { error: 'not found' });
  } catch (e) {
    send(res, 500, { error: e.message });
  }
}).listen(PORT, '127.0.0.1', () => {
  console.log(`Curl dashboard: http://localhost:${PORT}`);
  keepAwake();
  startNgrok();
});
