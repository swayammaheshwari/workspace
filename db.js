// SQLite storage for users, login sessions and chat history (Node's built-in node:sqlite).
const crypto = require('crypto');
const { DatabaseSync } = require('node:sqlite');

const SESSION_MS = 30 * 24 * 60 * 60 * 1000;

const sha256 = (s) => crypto.createHash('sha256').update(s).digest('hex');

function hashPassword(password, salt = crypto.randomBytes(16).toString('hex')) {
  return `${salt}:${crypto.scryptSync(password, salt, 64).toString('hex')}`;
}
function passwordMatches(password, stored) {
  const next = hashPassword(password, stored.split(':')[0]);
  return crypto.timingSafeEqual(Buffer.from(next), Buffer.from(stored));
}
// Compared against when the user name does not exist, so both cases take the same time.
const NOBODY = hashPassword(crypto.randomBytes(16).toString('hex'));

function openDb(file) {
  const db = new DatabaseSync(file);
  db.exec(`
    PRAGMA journal_mode = WAL;
    PRAGMA foreign_keys = ON;
    CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, password TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS sessions (
      token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires_at INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS chats (
      id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      title TEXT NOT NULL, updated_at INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS messages (
      chat_id TEXT NOT NULL REFERENCES chats(id) ON DELETE CASCADE, position INTEGER NOT NULL,
      role TEXT NOT NULL, content TEXT NOT NULL, extra TEXT NOT NULL,
      PRIMARY KEY (chat_id, position)
    );
  `);

  const userByName = db.prepare('SELECT * FROM users WHERE username = ?');
  const owner = db.prepare('SELECT user_id FROM chats WHERE id = ?');

  return {
    hasUsers: () => !!db.prepare('SELECT 1 FROM users LIMIT 1').get(),

    // Creates the user, or changes the password (which signs out every browser).
    ensureUser(username, password) {
      const user = userByName.get(username);
      if (!user) {
        db.prepare('INSERT INTO users (username, password) VALUES (?, ?)').run(username, hashPassword(password));
      } else if (!passwordMatches(password, user.password)) {
        db.prepare('UPDATE users SET password = ? WHERE id = ?').run(hashPassword(password), user.id);
        db.prepare('DELETE FROM sessions WHERE user_id = ?').run(user.id);
      }
    },

    verify(username, password) {
      const user = userByName.get(String(username));
      const ok = passwordMatches(String(password), user ? user.password : NOBODY);
      return user && ok ? { id: user.id, username: user.username } : null;
    },

    createSession(userId) {
      const token = crypto.randomBytes(32).toString('hex');
      db.prepare('DELETE FROM sessions WHERE expires_at < ?').run(Date.now());
      db.prepare('INSERT INTO sessions VALUES (?, ?, ?)').run(sha256(token), userId, Date.now() + SESSION_MS);
      return token;
    },

    userFor: (token) =>
      db
        .prepare('SELECT users.id, users.username FROM sessions JOIN users ON users.id = user_id WHERE token_hash = ? AND expires_at > ?')
        .get(sha256(String(token)), Date.now()) || null,

    endSession: (token) => db.prepare('DELETE FROM sessions WHERE token_hash = ?').run(sha256(String(token))),

    listChats: (userId) =>
      db.prepare('SELECT id, title, updated_at AS updatedAt FROM chats WHERE user_id = ? ORDER BY updated_at DESC LIMIT 200').all(userId),

    getChat(userId, id) {
      const chat = db.prepare('SELECT id, title FROM chats WHERE id = ? AND user_id = ?').get(id, userId);
      if (!chat) return null;
      const rows = db.prepare('SELECT role, content, extra FROM messages WHERE chat_id = ? ORDER BY position').all(id);
      return { id: chat.id, title: chat.title, messages: rows.map((r) => ({ ...JSON.parse(r.extra), role: r.role, content: r.content })) };
    },

    saveChat(userId, id, title, messages) {
      const existing = owner.get(id);
      if (existing && existing.user_id !== userId) return false;
      db.exec('BEGIN');
      try {
        db.prepare(
          'INSERT INTO chats VALUES (?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET title = excluded.title, updated_at = excluded.updated_at'
        ).run(id, userId, String(title || 'New chat').slice(0, 200), Date.now());
        db.prepare('DELETE FROM messages WHERE chat_id = ?').run(id);
        const insert = db.prepare('INSERT INTO messages VALUES (?, ?, ?, ?, ?)');
        messages.forEach(({ role, content, ...extra }, i) => {
          insert.run(id, i, role === 'assistant' ? 'assistant' : 'user', String(content || ''), JSON.stringify(extra));
        });
        db.exec('COMMIT');
      } catch (err) {
        db.exec('ROLLBACK');
        throw err;
      }
      return true;
    },

    deleteChat: (userId, id) => db.prepare('DELETE FROM chats WHERE id = ? AND user_id = ?').run(id, userId).changes > 0,
  };
}

module.exports = { openDb };
