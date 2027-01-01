// Zero-dependency chat server for Ollama. It runs on your Mac: starts Ollama if needed, serves the
// chat on localhost, and opens an ngrok tunnel to a key-protected copy of the same API, which the
// GitHub Pages version of the chat calls.
const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const memory = require('./memory');
const services = require('./services');
const { openDb } = require('./db');

const ENV_FILE = path.join(__dirname, '.env');
if (fs.existsSync(ENV_FILE)) process.loadEnvFile(ENV_FILE);

const PORT = Number(process.env.PORT) || 3210;
const GATEWAY_PORT = Number(process.env.GATEWAY_PORT) || 3211;
const OLLAMA_URL = (process.env.OLLAMA_URL || 'http://localhost:11434').replace(/\/+$/, '');
const PAGES_URL = process.env.PAGES_URL || 'https://swayammaheshwari.github.io/workspace/';
const LOOPBACK = ['localhost', '127.0.0.1', '[::1]'];

// The key that protects the tunnel. Created once and kept in .env.
function apiKey() {
  if (!process.env.OLLAMA_API_KEY) {
    process.env.OLLAMA_API_KEY = crypto.randomBytes(32).toString('hex');
    fs.appendFileSync(ENV_FILE, `OLLAMA_API_KEY=${process.env.OLLAMA_API_KEY}\n`, { mode: 0o600 });
    console.log('Created a new access key in .env');
  }
  return process.env.OLLAMA_API_KEY;
}

const store = memory.fileStore(process.env.MEMORY_DIR || path.join(__dirname, 'memory'));
const state = { tunnelUrl: null, ollamaStartedByUs: false };

// ---------- login ----------
const db = openDb(process.env.DB_PATH || path.join(__dirname, 'chat.db'));
if (process.env.CHAT_USER && process.env.CHAT_PASSWORD) db.ensureUser(process.env.CHAT_USER, process.env.CHAT_PASSWORD);
if (!db.hasUsers()) {
  console.error('Set CHAT_USER and CHAT_PASSWORD in .env to create your login.');
  process.exit(1);
}

// Five wrong passwords lock sign-in for five minutes.
let failures = 0;
let lockedUntil = 0;
function checkLogin(username, password) {
  if (Date.now() < lockedUntil) {
    throw Object.assign(new Error('Too many wrong passwords. Try again in a few minutes.'), { status: 429 });
  }
  const user = db.verify(username, password);
  if (user) failures = 0;
  else if (++failures >= 5) {
    failures = 0;
    lockedUntil = Date.now() + 5 * 60 * 1000;
  }
  return user;
}

// A browser sends its session token. Scripts on this computer may use `curl -u name:password` instead.
function currentUser(req, local) {
  if (req.headers['x-session']) return db.userFor(req.headers['x-session']);
  const [, basic] = String(req.headers.authorization || '').match(/^Basic (.+)$/) || [];
  if (!local || !basic) return null;
  const [username, ...rest] = Buffer.from(basic, 'base64').toString().split(':');
  return checkLogin(username, rest.join(':'));
}

// ---------- helpers ----------
const sameSecret = (a, b) => {
  const hash = (s) => crypto.createHash('sha256').update(s).digest();
  return crypto.timingSafeEqual(hash(a), hash(b));
};

function sendJson(res, status, data) {
  res.writeHead(status, { 'content-type': 'application/json', 'cache-control': 'no-store' });
  res.end(JSON.stringify(data));
}

async function readJson(req) {
  // Requiring this content type stops other websites from posting here behind your back.
  if (!String(req.headers['content-type']).startsWith('application/json')) {
    throw Object.assign(new Error('Send JSON.'), { status: 415 });
  }
  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > 10_000_000) throw Object.assign(new Error('Request is too large.'), { status: 413 });
    chunks.push(chunk);
  }
  try {
    return JSON.parse(Buffer.concat(chunks).toString() || '{}');
  } catch {
    throw Object.assign(new Error('Invalid JSON.'), { status: 400 });
  }
}

function callOllama(pathname, body, signal) {
  return fetch(OLLAMA_URL + pathname, {
    method: body ? 'POST' : 'GET',
    headers: { 'content-type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
    signal,
  });
}

async function ollamaError(res) {
  const text = await res.text();
  try { return JSON.parse(text).error || text; } catch { return text.slice(0, 300) || res.statusText; }
}

// Yields the JSON objects of a streamed Ollama reply.
async function* ndjson(body) {
  const decoder = new TextDecoder();
  let buffer = '';
  for await (const part of body) {
    buffer += decoder.decode(part, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop();
    for (const line of lines) if (line.trim()) yield JSON.parse(line);
  }
  if (buffer.trim()) yield JSON.parse(buffer);
}

async function runTool(call) {
  const { name, arguments: args = {} } = call.function || {};
  try {
    if (name === 'save_memory') {
      const saved = await store.save(args);
      return { event: { action: saved.updated ? 'updated' : 'saved', ...saved }, result: `Saved memory "${saved.name}".` };
    }
    if (name === 'delete_memory') {
      const removed = await store.remove(args.name);
      return removed
        ? { event: { action: 'deleted', name: args.name }, result: `Deleted memory "${args.name}".` }
        : { result: `No memory called "${args.name}".` };
    }
    return { result: `Unknown tool ${name}.` };
  } catch (err) {
    return { result: `Error: ${err.message}` };
  }
}

// One user turn: stream the reply, and if the model uses a memory tool, run it and let it continue.
async function chat(req, res) {
  const { model, messages, think, useMemory = true } = await readJson(req);
  if (!model || !Array.isArray(messages)) return sendJson(res, 400, { error: 'model and messages are required.' });

  const abort = new AbortController();
  res.on('close', () => abort.abort()); // Stop button: stop the generation too.

  const history = messages.map(({ role, content }) => ({ role, content }));
  if (useMemory) history.unshift({ role: 'system', content: memory.systemPrompt(await store.list()) });

  res.writeHead(200, { 'content-type': 'application/x-ndjson', 'cache-control': 'no-store', 'x-accel-buffering': 'no' });
  const send = (data) => res.write(JSON.stringify(data) + '\n');

  try {
    for (let round = 0; round < 4; round++) {
      const body = { model, messages: history, think: !!think, stream: true };
      if (useMemory && round < 3) body.tools = memory.TOOLS;
      const upstream = await callOllama('/api/chat', body, abort.signal);
      if (!upstream.ok) throw new Error(await ollamaError(upstream));

      const reply = { role: 'assistant', content: '', thinking: '', tool_calls: [] };
      for await (const chunk of ndjson(upstream.body)) {
        if (chunk.error) throw new Error(chunk.error);
        const m = chunk.message || {};
        reply.content += m.content || '';
        reply.thinking += m.thinking || '';
        if (m.tool_calls) reply.tool_calls.push(...m.tool_calls);
        if (m.content || m.thinking) send({ content: m.content, thinking: m.thinking });
        if (chunk.done) send({ stats: { tokens: chunk.eval_count, nanos: chunk.eval_duration } });
      }

      if (!reply.tool_calls.length) break;
      history.push(reply);
      for (const call of reply.tool_calls) {
        const { event, result } = await runTool(call);
        if (event) send({ memory: event });
        history.push({ role: 'tool', tool_name: call.function?.name, content: result });
      }
    }
  } catch (err) {
    if (!abort.signal.aborted) send({ error: err.message });
  }
  res.end();
}

// The API. Used by the local page directly and by the GitHub Pages page through the tunnel.
async function api(req, res, pathname, local = false) {
  if (pathname === '/api/login' && req.method === 'POST') {
    const { username, password } = await readJson(req);
    const user = checkLogin(username, password);
    if (!user) return sendJson(res, 401, { error: 'Wrong username or password.' });
    return sendJson(res, 200, { token: db.createSession(user.id), username: user.username });
  }
  const user = currentUser(req, local);
  if (!user) return sendJson(res, 401, { error: 'Please sign in.', code: 'login' });

  if (pathname === '/api/logout' && req.method === 'POST') {
    db.endSession(req.headers['x-session'] || '');
    return sendJson(res, 200, { ok: true });
  }
  // A one-click link that connects the GitHub Pages site. Only offered locally: it holds the key.
  if (pathname === '/api/connect' && req.method === 'GET' && local) {
    if (!state.tunnelUrl) return sendJson(res, 503, { error: 'The tunnel is not up yet.' });
    return sendJson(res, 200, { link: `${PAGES_URL}#${new URLSearchParams({ server: state.tunnelUrl, key: apiKey() })}` });
  }
  if (pathname === '/api/chats' && req.method === 'GET') return sendJson(res, 200, { chats: db.listChats(user.id) });
  const [, chatId] = pathname.match(/^\/api\/chats\/([\w-]{1,64})$/) || [];
  if (chatId && req.method === 'GET') {
    const found = db.getChat(user.id, chatId);
    return found ? sendJson(res, 200, found) : sendJson(res, 404, { error: 'Chat not found.' });
  }
  if (chatId && req.method === 'PUT') {
    const { title, messages } = await readJson(req);
    if (!Array.isArray(messages)) return sendJson(res, 400, { error: 'messages are required.' });
    const saved = db.saveChat(user.id, chatId, title, messages);
    return saved ? sendJson(res, 200, { ok: true }) : sendJson(res, 403, { error: 'Not your chat.' });
  }
  if (chatId && req.method === 'DELETE') return sendJson(res, 200, { removed: db.deleteChat(user.id, chatId) });

  if (pathname === '/api/status' && req.method === 'GET') {
    return sendJson(res, 200, { ollama: await services.isUp(OLLAMA_URL), ...state });
  }
  if (pathname === '/api/models' && req.method === 'GET') {
    const upstream = await callOllama('/api/tags', null, AbortSignal.timeout(10000));
    if (!upstream.ok) return sendJson(res, 502, { error: await ollamaError(upstream) });
    return sendJson(res, 200, await upstream.json());
  }
  if (pathname === '/api/chat' && req.method === 'POST') return chat(req, res);
  if (pathname === '/api/memory' && req.method === 'GET') return sendJson(res, 200, { memories: await store.list() });
  if (pathname === '/api/memory' && req.method === 'POST') {
    const body = await readJson(req);
    if (!String(body.content || '').trim()) return sendJson(res, 400, { error: 'content is required.' });
    return sendJson(res, 200, { memory: await store.save(body) });
  }
  if (pathname.startsWith('/api/memory/') && req.method === 'DELETE') {
    return sendJson(res, 200, { removed: await store.remove(decodeURIComponent(pathname.slice('/api/memory/'.length))) });
  }
  sendJson(res, 404, { error: 'Not found' });
}

const handle = (fn) => (req, res) =>
  fn(req, res).catch((err) => {
    if (res.headersSent) return res.end();
    sendJson(res, err.status || 502, { error: err.message });
  });

// ---------- local web server (this computer only, no key needed) ----------
const FILES = {
  '/': ['index.html', 'text/html'],
  '/index.html': ['index.html', 'text/html'],
  '/app.js': ['app.js', 'text/javascript'],
  '/style.css': ['style.css', 'text/css'],
};

const web = http.createServer(
  handle(async (req, res) => {
    const { pathname } = new URL(req.url, 'http://x');
    // Refuse other host names, so a website cannot reach this server by pointing its domain here.
    if (!LOOPBACK.includes(String(req.headers.host).replace(/:\d+$/, ''))) {
      return sendJson(res, 403, { error: 'Open this app through localhost.' });
    }
    if (FILES[pathname] && req.method === 'GET') {
      const [file, type] = FILES[pathname];
      res.writeHead(200, { 'content-type': `${type}; charset=utf-8`, 'cache-control': 'no-cache' });
      return fs.createReadStream(path.join(__dirname, file)).pipe(res);
    }
    await api(req, res, pathname, true);
  })
);

// ---------- gateway: what the tunnel reaches ----------
// The same API, needing the access key as well as a login. Models cannot be pulled or deleted.
function startGateway() {
  const key = apiKey();
  const gateway = http.createServer(
    handle(async (req, res) => {
      // The Pages site is on another origin, so the browser needs these to allow the calls.
      res.setHeader('access-control-allow-origin', '*');
      res.setHeader('access-control-allow-headers', 'authorization, content-type, x-session, ngrok-skip-browser-warning');
      res.setHeader('access-control-allow-methods', 'GET, POST, PUT, DELETE');
      res.setHeader('access-control-max-age', '600');
      if (req.method === 'OPTIONS') {
        res.writeHead(204);
        return res.end();
      }
      if (!sameSecret(String(req.headers.authorization || ''), `Bearer ${key}`)) {
        return sendJson(res, 401, { error: 'Wrong or missing access key.', code: 'key' });
      }
      await api(req, res, new URL(req.url, 'http://x').pathname);
    })
  );
  gateway.on('error', (err) => console.error(`Tunnel is off: port ${GATEWAY_PORT} is not available (${err.code}).`));
  gateway.listen(GATEWAY_PORT, '127.0.0.1', () => {
    if (process.env.TUNNEL === 'off') return;
    services.startTunnel(GATEWAY_PORT, process.env.NGROK_URL, (url) => {
      state.tunnelUrl = url;
      if (url) console.log(`Tunnel: ${url}  (needs the key in .env)`);
    });
  });
}

web.on('error', (err) => {
  if (err.code === 'EADDRINUSE') {
    console.error(
      `Port ${PORT} is already in use. The chat may already be running at http://localhost:${PORT}.\n` +
        `To start a second copy, pick another port:  PORT=3300 node ${path.relative(process.cwd(), __filename)}`
    );
  } else {
    console.error(`Could not start the server: ${err.message}`);
  }
  process.exit(1);
});

web.listen(PORT, '127.0.0.1', async () => {
  console.log(`Chat: http://localhost:${PORT}`);
  state.ollamaStartedByUs = (await services.ensureOllama(OLLAMA_URL)).startedByUs;
  startGateway();
});
