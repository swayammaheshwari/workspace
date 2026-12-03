# **Skill Workspace — Architecture & Implementation Plan**

For your use case, I'd build this as a **personal, GitHub-backed Skill Management Studio**.

The application itself will be hosted on GitHub Pages, and the same repository will store both the application source code and your skills.

The important design principle: **GitHub is the source of truth.** You don't need a separate database, server, or storage service.

## **1. Overall architecture**

**Skill Workspace UI**

React + Vite + Tailwind CSS

**Skill Editor**

Markdown editing & preview

**Repository Explorer**

Browse skill folders

**GitHub REST API**

Read, create, update and delete files

**Single GitHub Repository**

skill-workspace/

src/

Application source

skills/

Your skill library

package.json

vite.config.ts

## **2. Repository structure**

I'd recommend this structure:

```
skill-workspace/
│
├── .github/
│   └── workflows/
│       └── deploy.yml
│
├── public/
│   └── favicon.svg
│
├── src/
│   ├── components/
│   │   ├── Sidebar.tsx
│   │   ├── SkillEditor.tsx
│   │   ├── MarkdownPreview.tsx
│   │   └── CommitDialog.tsx
│   │
│   ├── pages/
│   │   ├── Dashboard.tsx
│   │   ├── SkillDetails.tsx
│   │   └── Settings.tsx
│   │
│   ├── services/
│   │   ├── github.ts
│   │   ├── skills.ts
│   │   └── auth.ts
│   │
│   ├── hooks/
│   │   └── useSkills.ts
│   │
│   ├── types/
│   │   └── skill.ts
│   │
│   ├── App.tsx
│   └── main.tsx
│
├── skills/
│   ├── api-documentation/
│   │   └── SKILL.md
│   ├── code-review/
│   │   └── SKILL.md
│   └── debugging/
│       └── SKILL.md
│
├── index.html
├── package.json
├── vite.config.ts
└── tsconfig.json
```

This keeps the application code separate from the actual skill content.

## **3. Authentication and GitHub integration**

For a personal workspace, I'd avoid building a backend initially.

Use a **fine-grained Personal Access Token (PAT)**.

### **Initial setup**

1. Open GitHub Settings.
2. Go to Developer settings → Personal access tokens → Fine-grained tokens.
3. Generate a token.
4. Select only your `skill-workspace` repository.
5. Grant these permissions:

| Permission | Access         |
| ---------- | -------------- |
| Contents   | Read and write |
| Metadata   | Read-only      |

You don't need Administration, Actions, or Pages permissions for normal skill management.

GitHub officially supports these permissions for its repository Contents API.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.github.com\&sz=32)

GitHub Docs+1



### **Authentication flow**

1. Open Skill Workspace.
2. Enter your GitHub token.
3. Validate the token using GitHub's `/user` API.
4. Fetch the repository and its skill folders.
5. Keep the token in memory or session storage for the active session.
6. Clear credentials when logging out.

**Security warning:** A token entered in a static application is accessible to its JavaScript runtime. Never embed it in source code, commit it, or store it in localStorage. Session storage is preferable to persistent storage, but it is not protection against XSS. Keep dependencies controlled and sanitize Markdown rendering.

For a stronger authentication experience later, introduce a GitHub App and a small backend to issue short-lived credentials.

## **4. GitHub API implementation**

You need only a few API operations.

| Feature                  | GitHub endpoint                                |
| ------------------------ | ---------------------------------------------- |
| Validate authentication  | `GET /user`                                    |
| Fetch repository details | `GET /repos/{owner}/{repo}`                    |
| List skill folders       | `GET /repos/{owner}/{repo}/contents/skills`    |
| Read skill               | `GET /repos/{owner}/{repo}/contents/{path}`    |
| Create skill             | `PUT /repos/{owner}/{repo}/contents/{path}`    |
| Update skill             | `PUT /repos/{owner}/{repo}/contents/{path}`    |
| Delete skill             | `DELETE /repos/{owner}/{repo}/contents/{path}` |

**Important implementation detail:** GitHub's Contents API requires the existing file's SHA when updating or deleting a file. Fetch the latest SHA immediately before committing, and handle `409` conflicts instead of overwriting concurrent changes.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.github.com\&sz=32)

GitHub Docs



Suggested service structure:

```
services/
├── github/
│   ├── client.ts
│   ├── repositories.ts
│   ├── contents.ts
│   └── commits.ts
│
└── skills/
    ├── listSkills.ts
    ├── getSkill.ts
    ├── createSkill.ts
    ├── updateSkill.ts
    ├── deleteSkill.ts
    └── validateSkill.ts
```

### **Example: Create a skill**

```
async function createSkill(
  name: string,
  content: string
) {
  const path = `skills/${name}/SKILL.md`;

  const response = await github.put(
    `/repos/${owner}/${repo}/contents/${path}`,
    {
      message: `Add skill: ${name}`,
      content: btoa(
        unescape(encodeURIComponent(content))
      ),
      branch: "main",
    }
  );

  return response;
}
```

For production code, use a proper UTF-8 Base64 encoder rather than relying on deprecated browser encoding functions.

## **5. Deployment architecture**

Use GitHub Actions to deploy the React application to GitHub Pages.

The workflow should run when application code changes, not every time you add a skill.

Example:

```
name: Deploy Skill Workspace

on:
  push:
    branches:
      - main
    paths-ignore:
      - 'skills/**'
      - 'README.md'

  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

concurrency:
  group: github-pages
  cancel-in-progress: true

jobs:
  deploy:
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}

    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm

      - run: npm ci
      - run: npm run build

      - uses: actions/upload-pages-artifact@v3
        with:
          path: dist

      - id: deployment
        uses: actions/deploy-pages@v4
```

Configure GitHub Pages to deploy using GitHub Actions.

One important distinction:

- Changing React application code → triggers a Pages deployment.
- Adding or editing `skills/**/SKILL.md` → commits directly to GitHub without rebuilding the website.
- The dashboard fetches the latest skill files whenever it refreshes.

This avoids unnecessary builds.

## **6. Application UI and features**

I'd build a three-panel interface.

**Skill Studio**

GitHub connected

**Library**

YOUR SKILLS

API Docs

Code Review

Debugging

**SKILL.md**

Editor

\---\
name: api-docs\
description: Generate API documentation\
\---\
\
\# API Documentation\
\
\## Instructions\
\
\- Explain API endpoints\
\- Include request examples\
\- Include response schemas\
\- Document errors

Markdown editor

No unsaved changes

&#x20;Commit changes

main · skills/api-docs/SKILL.md

GitHub synced

Illustrative workspace design, not a live application.

### **Feature breakdown**

| Feature                      | Priority |
| ---------------------------- | -------- |
| GitHub authentication        | P0       |
| Repository connection        | P0       |
| Skill explorer               | P0       |
| Create/edit SKILL.md         | P0       |
| Markdown preview             | P0       |
| GitHub commit                | P0       |
| Delete skill                 | P1       |
| Search and filter            | P1       |
| Commit history               | P1       |
| Import skill from local file | P1       |
| Download skill as ZIP        | P2       |
| Skill validation             | P2       |

## **7. Skill file format**

I recommend following the standard Agent Skills structure rather than inventing your own format.

Example:

```
---
name: api-documentation
description: Helps create and maintain API documentation.
---

# API Documentation

## Instructions

When documenting an API:

1. Explain the endpoint.
2. Include HTTP method.
3. Include request parameters.
4. Include request and response examples.
5. Explain possible errors.

## Examples

...
```

Each skill should have its own directory containing `SKILL.md`. You can later support additional files such as references, scripts and assets.

See the [Agent Skills specification](https://agentskills.io/specification?utm_source=chatgpt.com).

## **8. Implementation roadmap**

I'd divide development into four phases.

1. **Phase 1 — Project foundation**
   - Initialize React + Vite + TypeScript.
   - Configure Tailwind.
   - Set up GitHub Pages deployment.
   - Create the dashboard layout.
   - Configure repository settings.
2. **Phase 2 — GitHub integration**
   - Implement token authentication.
   - Implement repository explorer.
   - Read existing skill files.
   - Create, update and delete skills.
   - Handle GitHub API errors and conflicts.
3. **Phase 3 — Skill editor**
   - Integrate Monaco or CodeMirror.
   - Add Markdown preview.
   - Add YAML frontmatter validation.
   - Add save and commit workflow.
   - Add unsaved changes protection.
4. **Phase 4 — Polish and deployment**
   - Add search and filtering.
   - Add commit history.
   - Add import/export.
   - Test authentication and permissions.
   - Deploy to GitHub Pages.

## **9. Important architectural decisions**

| Decision         | Recommendation         |
| ---------------- | ---------------------- |
| Backend          | None initially         |
| Database         | None                   |
| Storage          | GitHub repository      |
| Authentication   | Fine-grained PAT       |
| Editor           | CodeMirror             |
| Frontend         | React + Vite           |
| Deployment       | GitHub Actions + Pages |
| Source of truth  | GitHub                 |
| State management | React state initially  |

One additional consideration: if your repository is public, the skill files will also be public. GitHub Pages hosting and repository visibility are separate concerns, so decide whether your skill library should be public or private before deployment.

## **10. Development starting point**

I'd use this as the initial project configuration:

**Project configuration**

Recommended

| Setting         | Value             |
| --------------- | ----------------- |
| Repository      | `skill-workspace` |
| Default branch  | `main`            |
| Framework       | React + Vite      |
| Language        | TypeScript        |
| Styling         | Tailwind CSS      |
| Editor          | CodeMirror        |
| Skill directory | `/skills`         |
| Deployment      | GitHub Pages      |
| Authentication  | Fine-grained PAT  |

**Initial command**

```
npm create vite@latest skill-workspace -- --template react-ts

cd skill-workspace

npm install
npm install react-router-dom
npm install @uiw/react-codemirror
npm install react-markdown remark-gfm
npm install yaml lucide-react
```

**My recommendation:** Keep the first version deliberately simple. Don't introduce Redux, a database, Express, or a separate deployment service. GitHub already provides versioning, persistence, history, and commits.

Useful documentation:

- [GitHub Contents API](https://docs.github.com/en/rest/repos/contents?utm_source=chatgpt.com)
- [GitHub Pages](https://docs.github.com/en/pages?utm_source=chatgpt.com)
- [GitHub API Authentication](https://docs.github.com/en/rest/authentication?utm_source=chatgpt.com)

The natural next step is to implement Phase 1 and Phase 2, then connect the editor to the actual repository.