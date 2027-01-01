const $ = (id) => document.getElementById(id);
const chatEl = $('chat'), list = $('list'), input = $('input'), sendBtn = $('send');
const modelSel = $('model'), thinkBox = $('think'), memoryBox = $('useMemory');

const el = (tag, className, text) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
};

// ---------- where the server is ----------
// Served by server.js: same address, no key. Served from GitHub Pages: your Mac's tunnel URL and key.
const HOSTED = !['localhost', '127.0.0.1', '[::1]'].includes(location.hostname);
let server = null;
try { server = JSON.parse(localStorage.getItem('server')); } catch {}
let session = localStorage.getItem('session');

function request(path, options = {}) {
  const headers = { ...options.headers };
  if (session) headers['x-session'] = session;
  if (!HOSTED) return fetch(path, { ...options, headers });
  if (!server) return Promise.reject(new Error('Not connected. Open ⚙ Connection and enter your tunnel URL and key.'));
  headers.authorization = `Bearer ${server.key}`;
  headers['ngrok-skip-browser-warning'] = '1';
  return fetch(server.url + path, { ...options, headers });
}

// A request that expects JSON. An expired or missing login brings up the sign-in screen.
async function api(url, options) {
  const res = await request(url, options);
  const data = await res.json().catch(() => ({}));
  if (data.code === 'login') showLogin();
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}
const jsonBody = (method, data) => ({ method, headers: { 'content-type': 'application/json' }, body: JSON.stringify(data) });

function setServer(url, key) {
  server = { url: url.trim().replace(/\/+$/, ''), key: key.trim() };
  localStorage.setItem('server', JSON.stringify(server));
}

// A connect link carries the details after "#", which is never sent to any web server.
function readConnectLink() {
  const link = new URLSearchParams(location.hash.slice(1));
  if (!HOSTED || !link.get('server') || !link.get('key')) return;
  history.replaceState(null, '', location.pathname);
  if (confirm(`Connect this chat to ${link.get('server')}? Only accept a link you made yourself.`)) {
    setServer(link.get('server'), link.get('key'));
  }
}

// ---------- saved chats (kept in SQLite on your Mac) ----------
let chats = [];
let current = null;      // the open chat, null while it is still empty
let controller = null;   // set while a reply is streaming
let models = [];

// Saves and deletes run one after another, so a late save cannot bring back a deleted chat.
let queue = Promise.resolve();
const enqueue = (job) => (queue = queue.then(job).catch((err) => console.error('Could not save history:', err.message)));
const save = (c) =>
  enqueue(() => (c.deleted ? null : api(`/api/chats/${c.id}`, jsonBody('PUT', { title: c.title, messages: c.messages }))));

async function loadChats() {
  const fresh = (await api('/api/chats')).chats;
  chats = fresh.map((c) => (current && c.id === current.id ? current : c));
  if (current && !chats.includes(current)) chats.unshift(current);
  renderSidebar();
}

// Chats saved in this browser before the database existed are moved over once.
async function importOldChats() {
  let old = [];
  try { old = JSON.parse(localStorage.getItem('chats')) || []; } catch {}
  for (const c of old) await api(`/api/chats/${c.id}`, jsonBody('PUT', { title: c.title, messages: c.messages }));
  localStorage.removeItem('chats');
}

function renderSidebar() {
  $('chats').replaceChildren(
    ...chats.map((c) => {
      const item = el('div', 'chat-item' + (c === current ? ' active' : ''));
      const title = el('button', 'title', c.title);
      title.onclick = () => openChat(c);
      const del = el('button', 'del', '✕');
      del.title = 'Delete chat';
      del.onclick = () => {
        c.deleted = true;
        chats = chats.filter((x) => x !== c);
        enqueue(() => api(`/api/chats/${c.id}`, { method: 'DELETE' }));
        if (c === current) openChat(null);
        else renderSidebar();
      };
      item.append(title, del);
      return item;
    })
  );
}

async function openChat(c) {
  controller?.abort();
  current = c;
  document.body.classList.remove('menu-open');
  list.replaceChildren();
  renderSidebar();
  if (!c) {
    showWelcome();
    return input.focus();
  }
  try {
    await queue;
    const { messages } = await api(`/api/chats/${c.id}`);
    if (current !== c) return;
    c.messages = messages;
    list.replaceChildren();
    for (const m of messages) {
      if (m.role === 'user') addUser(m.content);
      else addAssistant(m).finish();
    }
  } catch (err) {
    list.append(el('div', 'error', err.message));
  }
  chatEl.scrollTop = chatEl.scrollHeight;
  input.focus();
}

function showWelcome() {
  const box = el('div', 'welcome');
  box.append(el('h1', '', 'How can I help?'), el('div', 'muted', 'Running on your own model.'));
  const grid = el('div', 'suggestions');
  for (const text of [
    'Remember that I like short, direct answers.',
    'What do you remember about me?',
    'Explain how a tunnel like ngrok works.',
    'Write a JavaScript function that removes duplicates from an array.',
  ]) {
    const b = el('button', '', text);
    b.type = 'button';
    b.onclick = () => submit(text);
    grid.append(b);
  }
  box.append(grid);
  list.append(box);
}

// ---------- markdown ----------
const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// Inline styles. Text is escaped first, so model output can never inject HTML.
function inline(text) {
  return esc(text)
    .split(/(`[^`\n]+`)/)
    .map((part, i) =>
      i % 2
        ? `<code>${part.slice(1, -1)}</code>`
        : part
            .replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>')
            .replace(/(^|[^*\w])\*([^*\s][^*\n]*?)\*(?![*\w])/g, '$1<em>$2</em>')
            .replace(/\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
    )
    .join('');
}

const cells = (row) => row.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim());

function markdown(text) {
  const lines = text.split('\n');
  const out = [];
  const listItem = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/;
  for (let i = 0; i < lines.length; ) {
    const line = lines[i];
    const fence = line.match(/^\s*```([\w+#.-]*)/);
    if (fence) {
      const code = [];
      for (i++; i < lines.length && !/^\s*```\s*$/.test(lines[i]); i++) code.push(lines[i]);
      i++;
      out.push(`<div class="code"><div class="code-head"><span>${esc(fence[1] || 'code')}</span><button type="button" class="copy">Copy</button></div><pre><code>${esc(code.join('\n'))}</code></pre></div>`);
    } else if (!line.trim()) {
      i++;
    } else if (/^#{1,6}\s/.test(line)) {
      const level = Math.min(5, line.match(/^#+/)[0].length + 2);
      out.push(`<h${level}>${inline(line.replace(/^#+\s*/, ''))}</h${level}>`);
      i++;
    } else if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) {
      out.push('<hr>');
      i++;
    } else if (line.includes('|') && /^\s*\|?\s*:?-{2,}/.test(lines[i + 1] || '')) {
      const head = cells(line);
      const rows = [];
      for (i += 2; i < lines.length && lines[i].includes('|'); i++) rows.push(cells(lines[i]));
      out.push(`<div class="table"><table><thead><tr>${head.map((c) => `<th>${inline(c)}</th>`).join('')}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`);
    } else if (listItem.test(line)) {
      const ordered = /^\s*\d/.test(line);
      const start = ordered ? parseInt(line.trim(), 10) : 1;
      const items = [];
      while (i < lines.length) {
        const m = lines[i].match(listItem);
        if (m) items.push({ depth: m[1].length, html: inline(m[3]) });
        else if (items.length && /^\s+\S/.test(lines[i]) && !lines[i].includes('```')) items[items.length - 1].html += '<br>' + inline(lines[i].trim());
        else break;
        i++;
      }
      const tag = ordered ? 'ol' : 'ul';
      const base = items[0].depth;
      out.push(`<${tag}${ordered ? ` start="${start}"` : ''}>${items.map((it) => `<li style="margin-left:${Math.min(3, Math.floor((it.depth - base) / 2)) * 18}px">${it.html}</li>`).join('')}</${tag}>`);
    } else if (/^>\s?/.test(line)) {
      const quote = [];
      for (; i < lines.length && /^>\s?/.test(lines[i]); i++) quote.push(inline(lines[i].replace(/^>\s?/, '')));
      out.push(`<blockquote>${quote.join('<br>')}</blockquote>`);
    } else {
      const para = [inline(line)];
      for (i++; i < lines.length && lines[i].trim() && !/^(\s*```|#{1,6}\s|>|\s*([-*+]|\d+[.)])\s)/.test(lines[i]) && !lines[i].includes('|'); i++) para.push(inline(lines[i]));
      out.push(`<p>${para.join('<br>')}</p>`);
    }
  }
  return out.join('');
}

function copyText(text, button) {
  const label = button.textContent;
  navigator.clipboard.writeText(text).then(
    () => { button.textContent = 'Copied'; setTimeout(() => (button.textContent = label), 1200); },
    () => {}
  );
}
list.addEventListener('click', (e) => {
  if (e.target.matches('.code .copy')) copyText(e.target.closest('.code').querySelector('code').textContent, e.target);
});

// ---------- messages ----------
const nearBottom = () => chatEl.scrollHeight - chatEl.scrollTop - chatEl.clientHeight < 90;

function addUser(text) {
  list.querySelector('.welcome')?.remove();
  const node = el('div', 'msg user');
  node.append(el('div', 'bubble', text));
  list.append(node);
}

// Builds an assistant message and returns functions to update it while streaming.
function addAssistant(msg) {
  const node = el('div', 'msg assistant');
  const details = el('details', 'thinking');
  const summary = el('summary');
  const label = el('span', '', 'Thinking…');
  summary.append(el('span', 'spark', '✳'), label);
  const thought = el('div', 'body md');
  details.append(summary, thought);
  details.hidden = true;
  const chips = el('div', 'chips');
  const answer = el('div', 'answer md');
  const meta = el('div', 'meta');
  node.append(details, chips, answer, meta);
  list.append(node);

  let startedAt = 0, timer = null, frame = 0, live = true;

  function paint() {
    frame = 0;
    const stick = nearBottom();
    if (msg.thinking) {
      details.hidden = false;
      const follow = thought.scrollHeight - thought.scrollTop - thought.clientHeight < 40;
      thought.innerHTML = markdown(msg.thinking);
      if (follow) thought.scrollTop = thought.scrollHeight;
    }
    chips.replaceChildren(...(msg.memories || []).map((m) => el('span', 'chip', `🧠 Memory ${m.action}: ${m.name}`)));
    if (msg.content) answer.innerHTML = markdown(msg.content);
    else if (live && !msg.thinking) answer.innerHTML = '<div class="typing"><span></span><span></span><span></span></div>';
    else answer.replaceChildren();
    if (stick) chatEl.scrollTop = chatEl.scrollHeight;
  }

  function endThinking() {
    if (!details.classList.contains('live')) return;
    clearInterval(timer);
    details.classList.remove('live');
    msg.secs = Math.max(1, Math.round((Date.now() - startedAt) / 1000));
    label.textContent = `Thought for ${msg.secs}s`;
    details.open = false;
  }

  return {
    update(kind) {
      if (kind === 'thinking' && !details.classList.contains('live')) {
        startedAt = Date.now() - (msg.secs || 0) * 1000;
        details.classList.add('live');
        details.open = true;
        timer = setInterval(() => (label.textContent = `Thinking… ${Math.round((Date.now() - startedAt) / 1000)}s`), 1000);
      }
      if (kind === 'content') endThinking();
      if (!frame) frame = requestAnimationFrame(paint);
    },
    finish() {
      live = false;
      cancelAnimationFrame(frame);
      paint();
      if (details.classList.contains('live')) endThinking();
      else if (msg.thinking) label.textContent = msg.secs ? `Thought for ${msg.secs}s` : 'Thoughts';
      if (msg.error) answer.append(el('div', 'error', msg.error));
      meta.replaceChildren();
      if (msg.content) {
        const copy = el('button', 'copy', 'Copy');
        copy.type = 'button';
        copy.onclick = () => copyText(msg.content, copy);
        meta.append(copy);
      }
      if (msg.speed) meta.append(el('span', '', msg.speed));
      if (msg.stopped) meta.append(el('span', '', 'Stopped'));
    },
  };
}

// ---------- sending ----------
// "/remember something" saves a memory directly, without asking the model.
async function remember(content) {
  list.querySelector('.welcome')?.remove();
  try {
    const { memory } = await api('/api/memory', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ content }),
    });
    list.append(el('div', 'chips', `🧠 Memory saved: ${memory.name}`));
    loadMemories();
  } catch (err) {
    list.append(el('div', 'error', err.message));
  }
  chatEl.scrollTop = chatEl.scrollHeight;
}

async function submit(text) {
  const note = text.match(/^\/remember\s+([\s\S]+)/);
  if (note) return remember(note[1]);
  if (controller || !modelSel.value || (current && !current.messages)) return;
  if (!current) {
    current = { id: crypto.randomUUID(), title: text.slice(0, 48), messages: [] };
    chats.unshift(current);
  }
  const thisChat = current;
  thisChat.messages.push({ role: 'user', content: text });
  addUser(text);
  renderSidebar();
  save(thisChat);

  const msg = { role: 'assistant', content: '', thinking: '', memories: [] };
  const ui = addAssistant(msg);
  ui.update();
  chatEl.scrollTop = chatEl.scrollHeight;

  const history = thisChat.messages.filter((m) => m.content).map(({ role, content }) => ({ role, content }));
  const myController = (controller = new AbortController());
  setBusy(true);
  try {
    const res = await request('/api/chat', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      signal: myController.signal,
      body: JSON.stringify({
        model: modelSel.value,
        messages: history,
        think: thinkBox.checked && !thinkBox.disabled,
        useMemory: memoryBox.checked,
      }),
    });
    if (!res.ok) {
      const problem = await res.json().catch(() => ({}));
      if (problem.code === 'login') showLogin();
      throw new Error(problem.error || res.statusText);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop();
      for (const line of lines) {
        if (!line.trim()) continue;
        const data = JSON.parse(line);
        if (data.error) throw new Error(data.error);
        if (data.thinking) { msg.thinking += data.thinking; ui.update('thinking'); }
        if (data.content) { msg.content += data.content; ui.update('content'); }
        if (data.memory) { msg.memories.push(data.memory); ui.update(); loadMemories(); }
        if (data.stats?.nanos) msg.speed = `${(data.stats.tokens / (data.stats.nanos / 1e9)).toFixed(1)} tokens/s`;
      }
    }
  } catch (err) {
    if (myController.signal.aborted) msg.stopped = true;
    else msg.error = err.message;
  } finally {
    ui.finish();
    thisChat.messages.push(msg);
    save(thisChat);
    if (controller === myController) {
      controller = null;
      setBusy(false);
    }
  }
}

function setBusy(busy) {
  sendBtn.textContent = busy ? '■' : '↑';
  sendBtn.setAttribute('aria-label', busy ? 'Stop' : 'Send');
  sendBtn.classList.toggle('stop', busy);
  if (!busy) input.focus();
}

$('form').onsubmit = (e) => {
  e.preventDefault();
  if (controller) return controller.abort();
  const text = input.value.trim();
  if (!text || (!modelSel.value && !text.startsWith('/remember'))) return;
  input.value = '';
  input.style.height = 'auto';
  submit(text);
};
input.onkeydown = (e) => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    if (!controller) $('form').requestSubmit();
  }
};
input.oninput = () => {
  input.style.height = 'auto';
  input.style.height = Math.min(input.scrollHeight, 190) + 'px';
};
$('new').onclick = () => openChat(null);
$('menu').onclick = () => document.body.classList.toggle('menu-open');
chatEl.onclick = () => document.body.classList.remove('menu-open');

// ---------- memory ----------
async function loadMemories() {
  try {
    const { memories } = await api('/api/memory');
    $('memCount').textContent = memories.length;
    const rows = memories.map((m) => {
      const row = el('div', 'mem');
      const text = el('div');
      text.append(el('strong', '', m.name), el('small', '', m.type), el('p', '', m.content));
      const del = el('button', 'icon', '✕');
      del.type = 'button';
      del.title = 'Forget this';
      del.onclick = async () => {
        await api(`/api/memory/${encodeURIComponent(m.name)}`, { method: 'DELETE' });
        loadMemories();
      };
      row.append(text, del);
      return row;
    });
    $('memList').replaceChildren(...(rows.length ? rows : [el('p', 'muted', 'Nothing saved yet.')]));
  } catch (err) {
    $('memList').replaceChildren(el('div', 'error', err.message));
  }
}
$('openMemory').onclick = () => { loadMemories(); $('memory').showModal(); };
$('closeMemory').onclick = () => $('memory').close();
$('memForm').onsubmit = async (e) => {
  e.preventDefault();
  try {
    await api('/api/memory', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ name: $('memName').value, content: $('memContent').value }),
    });
    $('memForm').reset();
    loadMemories();
  } catch (err) {
    alert(err.message);
  }
};

// ---------- models and status ----------
async function loadModels() {
  try {
    models = (await api('/api/models')).models || [];
    modelSel.replaceChildren(...models.map((m) => new Option(m.name, m.name)));
    const saved = localStorage.getItem('model');
    if (models.some((m) => m.name === saved)) modelSel.value = saved;
    if (!models.length) modelSel.add(new Option('No models installed', ''));
  } catch {
    models = [];
    modelSel.replaceChildren(new Option('Ollama not reachable', ''));
  }
  syncThinkToggle();
}
function syncThinkToggle() {
  const m = models.find((x) => x.name === modelSel.value);
  thinkBox.disabled = !!m?.capabilities && !m.capabilities.includes('thinking');
}
modelSel.onchange = () => { localStorage.setItem('model', modelSel.value); syncThinkToggle(); };

async function checkStatus() {
  if (!session) return;
  let s = null;
  try { s = await api('/api/status'); } catch {}
  $('status').className = 'status ' + (s?.ollama ? 'ok' : 'bad');
  $('statusText').textContent = s ? (s.ollama ? 'Ollama running' : 'Ollama not reachable')
    : !HOSTED ? 'Server stopped' : server ? 'Cannot reach your Mac' : 'Not connected';
  $('tunnel').hidden = HOSTED || !s?.tunnelUrl;
  if (!$('tunnel').hidden) $('tunnel').textContent = '🌐 Copy Pages connect link';
  if (s?.ollama && !models.length) {
    loadModels();
    loadMemories();
  }
}
$('tunnel').onclick = async () => {
  try { copyText((await api('/api/connect')).link, $('tunnel')); } catch (err) { alert(err.message); }
};

$('openServer').hidden = !HOSTED;
$('openServer').onclick = () => {
  $('serverUrl').value = server?.url || '';
  $('serverKey').value = server?.key || '';
  $('server').showModal();
};
$('closeServer').onclick = () => $('server').close();
$('serverForm').onsubmit = (e) => {
  e.preventDefault();
  setServer($('serverUrl').value, $('serverKey').value);
  $('server').close();
  models = [];
  start();
};

// ---------- sign in ----------
function showLogin() {
  if (!$('login').hidden) return;
  controller?.abort();
  session = null;
  localStorage.removeItem('session');
  chats = [];
  current = null;
  list.replaceChildren();
  $('chats').replaceChildren();
  $('memList').replaceChildren();
  $('memCount').textContent = '0';
  $('memory').close();
  $('login').hidden = false;
  $('loginUser').focus();
}

async function start() {
  if (!session) return showLogin();
  checkStatus();
  try {
    await importOldChats();
    await loadChats();
  } catch (err) {
    console.error('Could not load history:', err.message);
  }
}

$('loginForm').onsubmit = async (e) => {
  e.preventDefault();
  $('loginError').hidden = true;
  try {
    const res = await request('/api/login', jsonBody('POST', { username: $('loginUser').value.trim(), password: $('loginPass').value }));
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || res.statusText);
    session = data.token;
    localStorage.setItem('session', session);
    $('loginForm').reset();
    $('login').hidden = true;
    openChat(null);
    start();
  } catch (err) {
    $('loginError').textContent = err.message;
    $('loginError').hidden = false;
  }
};
$('logout').onclick = async () => {
  await queue;
  await request('/api/logout', { method: 'POST' }).catch(() => {});
  showLogin();
};
$('loginConnection').hidden = !HOSTED;
$('loginConnection').onclick = () => $('openServer').onclick();
window.addEventListener('focus', () => { if (session && !controller) loadChats().catch(() => {}); });

for (const box of [thinkBox, memoryBox]) {
  box.checked = localStorage.getItem(box.id) !== 'off';
  box.onchange = () => localStorage.setItem(box.id, box.checked ? 'on' : 'off');
}

readConnectLink();
openChat(null);
start();
if (HOSTED && !server) $('openServer').onclick();
setInterval(checkStatus, 5000);
