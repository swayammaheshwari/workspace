// File-based memory: one Markdown file per fact, plus a MEMORY.md index.
const fs = require('fs');
const path = require('path');

const TYPES = ['user', 'feedback', 'project', 'reference'];
const MAX_MEMORIES = 100;
const MAX_CONTENT = 2000;

function slug(name) {
  const s = String(name || '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 60);
  // "memory.md" would collide with the MEMORY.md index on macOS.
  return s === 'memory' ? 'memory-note' : s;
}

const oneLine = (s) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, 200);

function fileStore(dir) {
  const fileFor = (name) => path.join(dir, `${name}.md`);

  function list() {
    if (!fs.existsSync(dir)) return [];
    return fs
      .readdirSync(dir)
      .filter((f) => f.endsWith('.md') && f !== 'MEMORY.md')
      .sort()
      .map((f) => {
        const raw = fs.readFileSync(path.join(dir, f), 'utf8');
        const m = raw.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/);
        const head = m ? m[1] : '';
        const field = (k) => (head.match(new RegExp(`^${k}:[ \\t]*(.*)$`, 'm')) || [])[1] || '';
        return {
          name: f.slice(0, -3),
          description: field('description'),
          type: field('type') || 'user',
          content: (m ? m[2] : raw).trim(),
        };
      });
  }

  function writeIndex() {
    const lines = list().map((m) => `- [${m.name}](${m.name}.md) — ${m.description}`);
    fs.writeFileSync(path.join(dir, 'MEMORY.md'), lines.join('\n') + '\n');
  }

  function save({ name, description, type, content }) {
    const id = slug(name || description || content);
    const body = String(content || '').trim().slice(0, MAX_CONTENT);
    if (!id || !body) throw new Error('A memory needs a name and content.');
    fs.mkdirSync(dir, { recursive: true });
    const existed = fs.existsSync(fileFor(id));
    if (!existed && list().length >= MAX_MEMORIES) throw new Error('Memory is full. Delete something first.');
    const desc = oneLine(description || body);
    const kind = TYPES.includes(type) ? type : 'user';
    fs.writeFileSync(fileFor(id), `---\nname: ${id}\ndescription: ${desc}\ntype: ${kind}\n---\n\n${body}\n`);
    writeIndex();
    return { name: id, description: desc, type: kind, updated: existed };
  }

  function remove(name) {
    const id = slug(name);
    if (!id || !fs.existsSync(fileFor(id))) return false;
    fs.unlinkSync(fileFor(id));
    writeIndex();
    return true;
  }

  return { list: async () => list(), save: async (m) => save(m), remove: async (n) => remove(n) };
}

// ---------- what the model sees ----------
const TOOLS = [
  {
    type: 'function',
    function: {
      name: 'save_memory',
      description:
        'Save a lasting fact for future chats, such as who the user is, their preferences, their projects, or anything they ask you to remember. Reuse an existing name to update that memory.',
      parameters: {
        type: 'object',
        properties: {
          name: { type: 'string', description: 'Short kebab-case id, e.g. preferred-language' },
          description: { type: 'string', description: 'One line summary' },
          type: { type: 'string', enum: TYPES },
          content: { type: 'string', description: 'The fact itself' },
        },
        required: ['name', 'content'],
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'delete_memory',
      description: 'Delete a saved memory that is wrong or that the user asks you to forget.',
      parameters: {
        type: 'object',
        properties: { name: { type: 'string' } },
        required: ['name'],
      },
    },
  },
];

function systemPrompt(memories) {
  const saved = memories.length
    ? memories.map((m) => `- ${m.name} (${m.type}): ${m.content}`).join('\n')
    : '(nothing saved yet)';
  return [
    'You are a helpful assistant with long-term memory.',
    'When the user tells you something worth keeping for later chats, or asks you to remember something, call save_memory.',
    'When they ask you to forget something, call delete_memory.',
    'Do not save small talk, one-off questions, passwords, keys or tokens.',
    'Use saved memories naturally, without announcing that you are reading them.',
    '',
    'Saved memories:',
    saved,
  ].join('\n');
}

module.exports = { fileStore, TOOLS, systemPrompt };
