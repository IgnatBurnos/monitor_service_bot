import os
from datetime import datetime
import docker
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

BOT_TOKEN = os.environ.get("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN env var is missing")

CONTAINER = os.environ.get("CONTAINER", "multiweatherbot")

# подключаемся к демону через /var/run/docker.sock
client = docker.from_env()

def get_status_text():
    try:
        c = client.containers.get(CONTAINER)
    except Exception:
        return f"""🛰 Status report: {CONTAINER}
• state: not_found
• health: n/a
• restarts: n/a
• started_at: n/a
• cpu/mem: n/a / n/a"""

    # state
    state = (c.attrs.get("State") or {}).get("Status", "n/a")

    # health
    health = (c.attrs.get("State") or {}).get("Health", {}).get("Status", "n/a")

    # restarts
    restarts = c.attrs.get("RestartCount", "n/a")

    # started_at
    started_at = (c.attrs.get("State") or {}).get("StartedAt", "n/a")
    if isinstance(started_at, str) and started_at != "n/a":
        started_at = started_at.split(".")[0]

    # cpu/mem: возьмём краткий snapshot через stats(stream=False)
    cpu = "n/a"
    mem = "n/a"
    try:
        stats = c.stats(stream=False)
        # память
        mem_usage = stats["memory_stats"]["usage"]
        mem = f"{mem_usage/1024/1024:.1f} MiB"
        # CPU (примерная формула для 1 snapshot)
        cpu_delta = stats["cpu_stats"]["cpu_usage"]["total_usage"] - stats["precpu_stats"]["cpu_usage"]["total_usage"]
        sys_delta = stats["cpu_stats"]["system_cpu_usage"] - stats["precpu_stats"]["system_cpu_usage"]
        if sys_delta > 0 and cpu_delta >= 0:
            perc = (cpu_delta / sys_delta) * len(stats["cpu_stats"]["cpu_usage"].get("percpu_usage", [0])) * 100.0
            cpu = f"{perc:.1f}%"
    except Exception:
        pass

    return f"""🛰 Status report: {CONTAINER}
• state: {state}
• health: {health}
• restarts: {restarts}
• started_at: {started_at}
• cpu/mem: {cpu} / {mem}"""

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("🔎 Статус сейчас", callback_data="status_now")]])
    await update.message.reply_text("Привет! Нажми кнопку, чтобы получить состояние сервиса.", reply_markup=kb)

async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(get_status_text())

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query.data == "status_now":
        await update.callback_query.answer("Получаю статус…")
        await update.callback_query.message.reply_text(get_status_text())

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status_cmd))
    app.add_handler(CallbackQueryHandler(button))
    app.run_polling()

if __name__ == "__main__":
    main()

