# Slack <-> GitHub Issues Bi-Directional Sync

A self-hosted Python service that provides full bi-directional synchronization between Slack and GitHub Issues.

## What It Does

### GitHub -> Slack
- New issues appear as rich interactive cards in a Slack channel
- Comments on issues appear as thread replies
- Label, assignee, and state changes update the Slack card in real-time

### Slack -> GitHub
- Thread replies in Slack become GitHub issue comments
- Stage dropdown (Triage / Ready for Code / In Progress / Done) manages GitHub labels
- Buttons: Close, Reopen, Assign to Me, Add Context
- `/ghissue` slash command creates new issues via modal

### Loop Prevention
Built-in fingerprint-based loop guard prevents infinite echo between the two platforms.

---

## Setup

### Prerequisites
- Python 3.12+
- A Slack workspace with admin access
- A GitHub repository you want to sync
- A server with a public URL (Railway, Fly.io, VPS, or ngrok for local dev)

### 1. Clone and Install

```bash
cd slack-github-sync
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Create a GitHub App

1. Go to **GitHub > Settings > Developer settings > GitHub Apps > New GitHub App**
2. Fill in:
   - **Name**: `Slack Issue Sync` (must be globally unique)
   - **Homepage URL**: Your server URL
   - **Webhook URL**: `https://<your-domain>/github/webhooks`
   - **Webhook secret**: Generate a random string (save this)
3. **Permissions** (Repository):
   - Issues: **Read & Write**
   - Metadata: **Read-only** (auto-selected)
4. **Subscribe to events**:
   - [x] Issues
   - [x] Issue comment
5. Click **Create GitHub App**
6. Note the **App ID** from the top of the settings page
7. Scroll to **Private keys** > **Generate a private key** (downloads a `.pem` file)
8. Go to **Install App** (left sidebar) > Install on your account
9. Select **Only select repositories** > pick your repo > Install
10. Note the **Installation ID** from the URL: `github.com/settings/installations/<THIS_NUMBER>`

### 3. Configure Your Slack App

Your existing Slack app needs these settings:

**OAuth & Permissions** — Add bot token scopes:
- `chat:write`
- `commands`
- `channels:history`
- `users:read`

**Event Subscriptions**:
- Enable events
- Request URL: `https://<your-domain>/slack/events`
- Subscribe to bot events:
  - `message.channels`

**Interactivity & Shortcuts**:
- Enable interactivity
- Request URL: `https://<your-domain>/slack/events`

**Slash Commands**:
- Create command: `/ghissue`
- Request URL: `https://<your-domain>/slack/events`
- Description: `Create a new GitHub issue`

After making changes, **reinstall the app** to your workspace.

### 4. Environment Variables

```bash
cp .env.example .env
```

Edit `.env` with your values:

```
SLACK_BOT_TOKEN=xoxb-your-token
SLACK_SIGNING_SECRET=your-signing-secret
SLACK_CHANNEL_ID=C0123456789

GITHUB_APP_ID=123456
GITHUB_PRIVATE_KEY="-----BEGIN RSA PRIVATE KEY-----\n...\n-----END RSA PRIVATE KEY-----"
GITHUB_WEBHOOK_SECRET=your-webhook-secret
GITHUB_INSTALLATION_ID=12345678
GITHUB_REPO_OWNER=your-org
GITHUB_REPO_NAME=your-repo

USER_MAP={"github_username": "SLACK_USER_ID", "another_user": "UXXXXXXXX"}
```

**Finding your Slack Channel ID**: Right-click the channel > View channel details > scroll to bottom.

**Finding Slack User IDs**: Click a user's profile > three dots menu > Copy member ID.

### 5. Create Stage Labels

```bash
python scripts/create_labels.py
```

This creates four labels in your GitHub repo:
- `stage:triage` (purple)
- `stage:ready-for-code` (green)
- `stage:in-progress` (yellow)
- `stage:done` (teal)

### 6. Run

**Local development** (with ngrok):
```bash
# Terminal 1: Start the server
uvicorn app.main:api --reload --port 3000

# Terminal 2: Expose via ngrok
ngrok http 3000
```
Update your Slack and GitHub webhook URLs with the ngrok URL.

**Production** (Docker):
```bash
docker build -t slack-github-sync .
docker run -p 3000:3000 --env-file .env -v ./data:/app/data slack-github-sync
```

### 7. Deploy to Railway

1. Push to a GitHub repo
2. Create a new Railway project > Deploy from GitHub
3. Add all environment variables
4. Attach a **Volume** mounted at `/app/data` (for SQLite persistence)
5. Railway will auto-detect the Dockerfile and deploy
6. Update webhook URLs in Slack and GitHub to your Railway domain

---

## Architecture

```
GitHub Webhooks ──> POST /github/webhooks ──> handlers.py ──> Slack Web API
                                                                    |
                                                            [SQLite mapping DB]
                                                            issue# <-> thread_ts
                                                                    |
Slack Events API ──> POST /slack/events ──> events.py ──> GitHub REST API
                                          actions.py
                                          commands.py
```

### Key Design Decisions

- **Single process**: FastAPI serves both GitHub webhooks and Slack Bolt on one port
- **SQLite**: Simple, zero-config mapping store. Works with Railway volumes
- **PyGithub (sync) + asyncio.to_thread**: GitHub SDK is synchronous, wrapped for async
- **Loop guard**: TTL-based fingerprint cache prevents infinite feedback loops
- **Block Kit**: Rich interactive Slack messages with dropdowns, buttons, and modals

---

## Troubleshooting

**Webhook not receiving events?**
- Check the webhook URL is correct and publicly accessible
- GitHub: Settings > Developer settings > GitHub Apps > Advanced > Recent Deliveries
- Slack: App settings > Event Subscriptions shows a green checkmark if verified

**Bot not responding to thread replies?**
- Ensure the bot is a member of the channel (invite with `/invite @your-bot`)
- Check `SLACK_CHANNEL_ID` matches the channel
- Verify `message.channels` is subscribed in Event Subscriptions

**Loop detection false positives?**
- Increase `ttl_seconds` in `LoopGuard` (default 60s)
- Check logs for "Loop guard matched" messages

**GitHub auth errors?**
- Ensure `GITHUB_PRIVATE_KEY` has proper newlines (not literal `\n` in some environments)
- Check the app is installed on the correct repository
- Verify `GITHUB_INSTALLATION_ID` is correct
