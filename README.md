# Creater : Swayam Maheshwari

# Local Chat

A chat UI for Ollama with visible thinking and file-based memory. No dependencies, Node 22+.
The page is hosted on GitHub Pages; the model and the memory stay on your Mac.

## Run on your Mac

    npm start

Open http://localhost:3210. This starts Ollama if it is not running (and stops it again on exit),
and opens an ngrok tunnel.

## Use it from GitHub Pages

1. In the repo: Settings → Pages → Deploy from a branch → `chat`, `/ (root)`.
2. Keep `npm start` running on your Mac.
3. At http://localhost:3210 click **Copy Pages connect link** and open that link.
   Or open the Pages site and enter the tunnel URL and the key from `.env` under ⚙ Connection.

The link contains your key, so do not share it. The tunnel URL changes on every restart unless you
set `NGROK_URL` in `.env` to a reserved ngrok domain.

## Add a memory

Say "remember that ..." in the chat, type `/remember ...`, or call the API:

    # on your Mac
    curl http://localhost:3210/api/memory -H 'content-type: application/json' \
      -d '{"content": "I prefer TypeScript", "name": "language", "type": "user"}'

    # from anywhere
    curl https://YOUR-TUNNEL/api/memory -H "Authorization: Bearer $OLLAMA_API_KEY" \
      -H 'content-type: application/json' -d '{"content": "I prefer TypeScript"}'

Only `content` is required. `type` is `user`, `feedback`, `project` or `reference`.
`GET /api/memory` lists them and `DELETE /api/memory/NAME` removes one.
Each memory is a Markdown file in `memory/`, which is not committed.
