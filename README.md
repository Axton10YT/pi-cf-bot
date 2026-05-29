# CF AI Discord Bot

Discord bot powered by Cloudflare Workers AI. Chat via DMs or @mention in any server. Per-user model switching via slash commands.

---

## Setup

### 1. Discord Bot

1. Go to https://discord.com/developers/applications → New Application
2. Bot tab → Add Bot → copy the **Token**
3. Under **Privileged Gateway Intents**, enable **Message Content Intent**
4. OAuth2 → URL Generator:
   - Scopes: `bot`, `applications.commands`
   - Bot Permissions: `Send Messages`, `Read Message History`, `Read Messages/View Channels`
5. Copy the generated URL → open it → add to your server
6. **Important for DMs**: Users can DM the bot directly after adding it to any mutual server. No special flag needed — discord.py handles DM events automatically.

### 2. Cloudflare

1. dash.cloudflare.com → top-right → your account ID (in the URL or sidebar)
2. My Profile → API Tokens → Create Token
   - Use "Edit Cloudflare Workers" template OR create custom with:
     - `Account > Workers AI > Edit`
   - Copy the token

### 3. Pi Setup

```bash
# Clone / copy files to Pi
mkdir ~/valley-cf-bot && cd ~/valley-cf-bot
# put bot.py, requirements.txt, cfbot.service here

# Create venv
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Create .env from example
cp .env.example .env
nano .env   # fill in your tokens

# Test run
python bot.py
```

### 4. Auto-start with systemd

```bash
# Edit the service file — update User= and paths if not using pi user
nano cfbot.service

sudo cp cfbot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable cfbot
sudo systemctl start cfbot

# Check status
sudo systemctl status cfbot
journalctl -u cfbot -f   # live logs
```

---

## Usage

| How | What it does |
|---|---|
| DM the bot | Chat directly, no server needed |
| @mention in server | Bot replies in that channel |
| `/model` | Pick your personal model (ephemeral, only you see it) |
| `/models` | List all models + your current one |
| `/clear` | Wipe conversation history for that channel/DM |

Conversation history is kept **per channel** (last 20 messages) in memory. Restarting the bot clears it. User model preferences are saved to `user_prefs.json`.

---

## Available Models

| Label | Model ID |
|---|---|
| Llama 3.3 70B (default) | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` |
| Llama 3.1 8B | `@cf/meta/llama-3.1-8b-instruct` |
| Mistral Small 3.1 24B | `@cf/mistralai/mistral-small-3.1-24b-instruct` |
| Gemma 3 12B | `@cf/google/gemma-3-12b-it` |
| QwQ 32B (reasoning) | `@cf/qwen/qwq-32b` |
| Qwen2.5 Coder 32B | `@cf/qwen/qwen2.5-coder-32b-instruct` |
| GLM-4.7 Flash | `@cf/zhipuai/glm-4.7-flash` |
| DeepSeek-R1 32B | `@cf/deepseek-ai/deepseek-r1-distill-qwen-32b` |
| GPT-OSS 20B | `@cf/openai/gpt-oss-20b` |
| Kimi K2.6 1T MoE | `@cf/moonshotai/kimi-k2.6` |

> Models are billed by Cloudflare neurons. Free tier gets 10,000 neurons/day.
> Add any model from https://developers.cloudflare.com/workers-ai/models/ to the AVAILABLE_MODELS list in bot.py.
