"""
Discord bot using Cloudflare Workers AI
- @mention or DM to chat
- /model <model_id> to set your model (free text, no 25-option cap)
- /models to browse all text-gen models
- /clear to wipe channel history
"""

import discord
from discord import app_commands
from discord.ext import commands
import aiohttp
import json
import os
from pathlib import Path

# ── Config ────────────────────────────────────────────────────────────────────
DISCORD_TOKEN  = os.environ["DISCORD_TOKEN"]
CF_ACCOUNT_ID  = os.environ["CF_ACCOUNT_ID"]
CF_API_TOKEN   = os.environ["CF_API_TOKEN"]
PREFS_FILE     = Path("user_prefs.json")

DEFAULT_MODEL  = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"

# All text-generation models from the CF Workers AI catalog (May 2026)
# Grouped for /models display. Add/remove as CF updates their catalog.
TEXT_GEN_MODELS = [
    # ── Meta Llama ──
    ("@cf/meta/llama-3.3-70b-instruct-fp8-fast",   "Llama 3.3 70B FP8 Fast ⚡ [default]"),
    ("@cf/meta/llama-3.1-8b-instruct",              "Llama 3.1 8B"),
    ("@cf/meta/llama-3.1-8b-instruct-awq",          "Llama 3.1 8B AWQ (int4)"),
    ("@cf/meta/llama-3.1-8b-instruct-fp8",          "Llama 3.1 8B FP8"),
    ("@cf/meta/llama-3.2-1b-instruct",              "Llama 3.2 1B (tiny)"),
    ("@cf/meta/llama-3.2-3b-instruct",              "Llama 3.2 3B"),
    ("@cf/meta/llama-3.2-11b-vision-instruct",      "Llama 3.2 11B Vision 👁️"),
    ("@cf/meta/llama-4-scout-17b-16e-instruct",     "Llama 4 Scout 17B MoE 👁️"),
    ("@cf/meta/llama-guard-3-8b",                   "Llama Guard 3 8B (safety classifier)"),
    # ── Qwen ──
    ("@cf/qwen/qwq-32b",                            "QwQ 32B 🧠 (reasoning)"),
    ("@cf/qwen/qwen2.5-coder-32b-instruct",         "Qwen2.5 Coder 32B 💻"),
    ("@cf/qwen/qwen3-30b-a3b-fp8",                  "Qwen3 30B A3B MoE 🧠"),
    # ── Google ──
    ("@cf/google/gemma-3-12b-it",                   "Gemma 3 12B (LoRA)"),
    ("@cf/google/gemma-4-26b-a4b-it",               "Gemma 4 26B MoE 👁️🧠"),
    ("@cf/aisingapore/gemma-sea-lion-v4-27b-it",    "SEA-LION 27B (Southeast Asian)"),
    # ── Mistral ──
    ("@cf/mistralai/mistral-small-3.1-24b-instruct","Mistral Small 3.1 24B 👁️"),
    # ── DeepSeek ──
    ("@cf/deepseek-ai/deepseek-r1-distill-qwen-32b","DeepSeek-R1 Distill Qwen 32B 🧠"),
    # ── OpenAI open-weight ──
    ("@cf/openai/gpt-oss-20b",                      "GPT-OSS 20B 🧠 (low latency)"),
    ("@cf/openai/gpt-oss-120b",                     "GPT-OSS 120B 🧠 (high reasoning)"),
    # ── Moonshot / Kimi ──
    ("@cf/moonshotai/kimi-k2.5",                    "Kimi K2.5 1T MoE 256k 👁️🧠"),
    ("@cf/moonshotai/kimi-k2.6",                    "Kimi K2.6 1T MoE 256k 👁️🧠"),
    # ── Zhipu ──
    ("@cf/zhipuai/glm-4.7-flash",                   "GLM-4.7 Flash (multilingual fast)"),
    # ── NVIDIA ──
    ("@cf/nvidia/nemotron-3-120b-a12b",             "Nemotron 3 120B MoE 🧠 (agentic)"),
    # ── IBM ──
    ("@cf/ibm/granite-4.0-h-micro",                 "Granite 4.0 Micro (function calling)"),
    # ── Misc ──
    ("@cf/nexusflow/starling-lm-7b-beta",           "Starling LM 7B Beta"),
    ("@cf/tinyllama/tinyllama-1.1b-chat-v1.0",      "TinyLlama 1.1B (ultra tiny)"),
    ("@cf/microsoft/phi-2",                          "Phi-2 (Microsoft, small)"),
    ("@cf/openchat/openchat-3.5-0106",              "OpenChat 3.5"),
    ("@cf/tiiuae/falcon-7b-instruct",               "Falcon 7B Instruct"),
    ("@cf/thebloke/discolm-german-7b-v1-awq",       "DiscoLM German 7B (German language)"),
    ("@cf/fblgit/una-cybertron-7b-v2-bf16",         "Cybertron 7B"),
]

MODEL_IDS = {m[0] for m in TEXT_GEN_MODELS}

# ── Pref storage ──────────────────────────────────────────────────────────────
def load_prefs() -> dict:
    if PREFS_FILE.exists():
        try:
            return json.loads(PREFS_FILE.read_text())
        except Exception:
            pass
    return {}

def save_prefs(prefs: dict):
    PREFS_FILE.write_text(json.dumps(prefs, indent=2))

user_prefs: dict = load_prefs()

def get_model(user_id: int) -> str:
    return user_prefs.get(str(user_id), DEFAULT_MODEL)

def set_model(user_id: int, model: str):
    user_prefs[str(user_id)] = model
    save_prefs(user_prefs)

# ── CF AI call ────────────────────────────────────────────────────────────────
async def call_cf_ai(model: str, messages: list[dict]) -> str:
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/ai/run/{model}"
    headers = {
        "Authorization": f"Bearer {CF_API_TOKEN}",
        "Content-Type":  "application/json",
    }
    async with aiohttp.ClientSession() as session:
        async with session.post(
            url, headers=headers,
            json={"messages": messages},
            timeout=aiohttp.ClientTimeout(total=60),
        ) as resp:
            data = await resp.json()

    if not data.get("success"):
        raise RuntimeError(f"CF AI error: {data.get('errors', [])}")

    result = data.get("result", {})
    return result.get("response") or result.get("answer") or str(result)

# ── Conversation history ──────────────────────────────────────────────────────
histories: dict[int, list[dict]] = {}
MAX_HISTORY = 20

def get_history(channel_id: int) -> list[dict]:
    return histories.setdefault(channel_id, [])

def push_history(channel_id: int, role: str, content: str):
    h = get_history(channel_id)
    h.append({"role": role, "content": content})
    if len(h) > MAX_HISTORY:
        histories[channel_id] = h[-MAX_HISTORY:]

# ── Bot ───────────────────────────────────────────────────────────────────────
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree

# ── /model — free text input, no 25-option cap ───────────────────────────────
@tree.command(name="model", description="Set your personal AI model by ID")
@app_commands.describe(model_id="Model ID e.g. @cf/meta/llama-3.3-70b-instruct-fp8-fast  (use /models to browse)")
async def cmd_model(interaction: discord.Interaction, model_id: str):
    model_id = model_id.strip()
    # Warn if unknown but still allow it — CF may have added new ones
    known = model_id in MODEL_IDS
    set_model(interaction.user.id, model_id)
    note = "" if known else "\n⚠️ That ID isn't in my local list — if it's wrong you'll get errors. Use `/models` to browse known ones."
    await interaction.response.send_message(
        f"✅ Your model is now `{model_id}`{note}",
        ephemeral=True,
    )

# ── /models — paginated list ──────────────────────────────────────────────────
@tree.command(name="models", description="Browse all available text-generation models")
async def cmd_models(interaction: discord.Interaction):
    current = get_model(interaction.user.id)
    lines = ["**Cloudflare Workers AI — Text Generation Models**\n▶ = your current model\n"]
    for model_id, label in TEXT_GEN_MODELS:
        marker = "▶" if model_id == current else "  "
        lines.append(f"{marker} `{model_id}`\n    {label}")
    text = "\n".join(lines)
    # Split if over 2000 chars
    if len(text) <= 1990:
        await interaction.response.send_message(text, ephemeral=True)
    else:
        await interaction.response.send_message(text[:1990], ephemeral=True)
        rest = text[1990:]
        chunks = [rest[i:i+1990] for i in range(0, len(rest), 1990)]
        for chunk in chunks:
            await interaction.followup.send(chunk, ephemeral=True)

# ── /clear ────────────────────────────────────────────────────────────────────
@tree.command(name="clear", description="Clear conversation history for this channel/DM")
async def cmd_clear(interaction: discord.Interaction):
    if interaction.channel_id in histories:
        del histories[interaction.channel_id]
    await interaction.response.send_message("🧹 Cleared.", ephemeral=True)

# ── /mymodel — show what you're currently using ───────────────────────────────
@tree.command(name="mymodel", description="Show which model you're currently using")
async def cmd_mymodel(interaction: discord.Interaction):
    m = get_model(interaction.user.id)
    label = next((l for mid, l in TEXT_GEN_MODELS if mid == m), "unknown")
    await interaction.response.send_message(f"Your current model: `{m}`\n{label}", ephemeral=True)

# ── Core reply logic ──────────────────────────────────────────────────────────
async def handle_message(message: discord.Message, user_input: str):
    async with message.channel.typing():
        model = get_model(message.author.id)
        push_history(message.channel.id, "user", user_input)

        system = (
            "You are a helpful AI assistant running on Cloudflare Workers AI. "
            "Be concise and friendly. You can say which model you are if asked."
        )
        messages = [{"role": "system", "content": system}] + get_history(message.channel.id)

        try:
            reply = await call_cf_ai(model, messages)
        except Exception as e:
            reply = f"⚠️ Error: {e}"

        push_history(message.channel.id, "assistant", reply)

        chunks = [reply[i:i+1990] for i in range(0, len(reply), 1990)]
        for i, chunk in enumerate(chunks):
            if i == 0:
                await message.reply(chunk)
            else:
                await message.channel.send(chunk)

# ── on_message ────────────────────────────────────────────────────────────────
@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    is_dm = isinstance(message.channel, discord.DMChannel)
    mentioned = bot.user in message.mentions if bot.user else False

    if is_dm:
        await handle_message(message, message.content.strip())
    elif mentioned:
        clean = message.content
        if bot.user:
            clean = clean.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "").strip()
        if clean:
            await handle_message(message, clean)
        else:
            await message.reply("Hey! Ask me something 👋  (or use `/models` to browse models)")

    await bot.process_commands(message)

# ── Startup ───────────────────────────────────────────────────────────────────
@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} ({bot.user.id})")
    try:
        synced = await tree.sync()
        print(f"Synced {len(synced)} slash command(s) globally")
    except Exception as e:
        print(f"Sync error: {e}")

bot.run(DISCORD_TOKEN)
