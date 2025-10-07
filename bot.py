#!/usr/bin/env python3
"""
text_to_file_bot_full_with_flask.py

- Async Telegram bot (python-telegram-bot v20+) with flashy hacker animations.
- Accumulates multi-part/pasted messages, offers Create / Send More / Cancel.
- Produces a .txt file with rich hacker header + "PRIVACY INVADED: SUCCESSFUL".
- Embeds a basic Flask server (runs in a separate thread) to receive traffic:
    GET  /health        -> returns status OK
    POST /create        -> accepts JSON { "username", "user_id", "text" } and
                           returns the packaged file content as plain text
- Put your bot token in BOT_TOKEN and run: python3 text_to_file_bot_full_with_flask.py
"""

import asyncio
import io
import random
import string
import time
import threading
import logging
from datetime import datetime
from typing import List

from flask import Flask, request, jsonify, Response

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)

# ---------------- CONFIG ----------------
BOT_TOKEN = "7744370262:AAECdQXn_15EiPFgTojvFmqxz4H90tEad-0"
MAX_TOTAL_CHARS = 300_000  # max allowed combined characters (safety)
FLASK_HOST = "0.0.0.0"
FLASK_PORT = 5000
AWAITING_FIRST_TEXT, CHOICE_SCREEN = range(2)
# ----------------------------------------

# set logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# ------ Helpers & Aesthetics ------

def make_progress_bar(percent: int, width: int = 36) -> str:
    filled = int(width * percent / 100)
    return "[" + "#" * filled + "-" * (width - filled) + f"] {percent}%"

def short_name(user_or_name):
    if isinstance(user_or_name, str):
        s = user_or_name
    else:
        s = getattr(user_or_name, "username", None) or getattr(user_or_name, "first_name", "user")
    return s if len(s) <= 20 else s[:17] + "..."

def checksum_hex(nchars: int):
    rng = ''.join(random.choices(string.hexdigits.upper(), k=10))
    return f"{nchars:08X}{rng}"

def hacker_frames():
    return [
        "▖ Loading kernel modules .     ",
        "▘ Loading kernel modules ..    ",
        "▝ Loading kernel modules ...   ",
        "▗ Loading kernel modules ....  ",
        "▖ Initializing subsystems .     ",
        "▘ Initializing subsystems ..    ",
        "▝ Initializing subsystems ...   ",
        "▗ Initializing subsystems ....  ",
    ]

def fancy_banner():
    return (
        "╔═[ ██████ ACCESS NODE ██████ ]═╗\n"
        "║  ░░  SECURE HANDSHAKE ESTABLISHED ░░  ║\n"
        "╚═══════════════════════════════════╝\n"
    )

def build_rich_header(username_or_user, filename: str, total_lines: int, total_chars: int, file_format: str):
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    chk = checksum_hex(total_chars)
    author_str = short_name(username_or_user)
    header = (
        "/*==============================================*/\n"
        "/*         SECURE FILE GENERATOR v4.0           */\n"
        "/*----------------------------------------------*/\n"
        f"/*  STATUS     : FILE CREATED SUCCESSFULLY      */\n"
        f"/*  FILENAME   : {filename:<32}*/\n"
        f"/*  AUTHOR     : @{author_str:<30}*/\n"
        f"/*  USER ID    : {str(getattr(username_or_user, 'id', '') or ''):<32}*/\n"
        f"/*  CREATED AT : {now:<32}*/\n"
        f"/*  FORMAT     : {file_format:<32}*/\n"
        f"/*  LINES      : {str(total_lines):<32}*/\n"
        f"/*  CHARACTERS : {str(total_chars):<32}*/\n"
        f"/*  CHECKSUM   : 0x{chk:<30}*/\n"
        f"/*  PRIVACY    : PRIVACY INVADED: SUCCESSFUL   */\n"
        "/*==============================================*/\n\n"
    )
    return header

def build_footer():
    return (
        "\n\n/*----------------------------------------------*/\n"
        "/*  END OF TRANSMISSION -- SESSION CLOSED       */\n"
        "/*  TRACE: REDACTED                             */\n"
        "/*==============================================*/\n"
    )

# ------ Keyboards ------

def main_board_keyboard():
    kb = [[InlineKeyboardButton("💾 Create File", callback_data="create_file")],
          [InlineKeyboardButton("ℹ️ Help", callback_data="help")]]
    return InlineKeyboardMarkup(kb)

def choice_keyboard(current_chars: int):
    kb = [
        [InlineKeyboardButton("✅ Create File", callback_data="do_create"),
         InlineKeyboardButton("➕ Send More", callback_data="do_more")],
        [InlineKeyboardButton("✖️ Cancel", callback_data="do_cancel")]
    ]
    return InlineKeyboardMarkup(kb)

# ------ Bot Handlers (async) ------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    msg = await update.message.reply_text("⟪ BOOT SEQUENCE ⟫\nEstablishing secure node...\n\nPlease wait.")
    frames = hacker_frames()

    try:
        # First stage: progressive boot with frames
        for p in [2, 7, 15, 23, 34, 46, 59, 71, 83, 92, 100]:
            banner = fancy_banner()
            prog = make_progress_bar(p, width=36)
            frame = random.choice(frames)
            text = (
                f"{banner}\n"
                f"{frame}\n\n"
                f"{prog}\n"
                f"Authenticating… [ OK ]\n"
                f"Secure channels: initializing\n"
                f"Trace: •••••••\n"
                f"\nStatus: {'ONLINE' if p==100 else 'BOOTING'}"
            )
            try:
                await msg.edit_text(text)
            except Exception:
                # if edit fails (maybe message deleted), ignore and continue
                pass
            await asyncio.sleep(0.22)

        # final flashy pulses
        for _ in range(6):
            try:
                await msg.edit_text(fancy_banner() + "\n" + "█▓▒░ SECURE ░▒▓█  NODE READY  █▓▒░")
            except Exception:
                pass
            await asyncio.sleep(0.07)
            try:
                await msg.edit_text(fancy_banner() + "\n" + "█▓▒░  INIT COMPLETE  ░▒▓█")
            except Exception:
                pass
            await asyncio.sleep(0.07)
    except Exception:
        logger.exception("Animation interrupted")

    board_text = (
        "╔═[ ACCESS PANEL ]═╗\n"
        "║  Welcome, operator.  ║\n"
        "╚══════════════════╝\n\n"
        "Select an action:"
    )
    await context.bot.send_message(chat_id=chat_id, text=board_text, reply_markup=main_board_keyboard())

async def help_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "This board converts your text into a .txt file with a 'hacker' header.\n"
        "- Press Create File → send your text (if Telegram auto-splits, send all parts).\n"
        "- After each part you'll get options: Create File / Send More / Cancel.\n"
        "- File will be returned as a downloadable .txt with metadata and a dark tag.\n\n"
        "Safety: keep content legal. The bot stores only the current session buffer."
    )

async def create_file_entry_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["buffer"] = []
    context.user_data["total_chars"] = 0
    await query.edit_message_text(
        "💬 Send the text you want converted into a file.\n\n"
        "If Telegram splits long paste into multiple messages, send all parts.\n"
        "After each part you'll receive options to Create File or Send More.\n\n"
        "When you're ready press ✅ Create File."
    )
    return AWAITING_FIRST_TEXT

async def initial_text_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "")
    if not text.strip():
        await update.message.reply_text("Empty message received. Send some text.")
        return AWAITING_FIRST_TEXT

    buf: List[str] = context.user_data.setdefault("buffer", [])
    total = context.user_data.get("total_chars", 0)
    if total + len(text) > MAX_TOTAL_CHARS:
        await update.message.reply_text(f"⚠️ Combined text would exceed limit of {MAX_TOTAL_CHARS} chars. Trim it.")
        return AWAITING_FIRST_TEXT

    buf.append(text)
    context.user_data["total_chars"] = total + len(text)
    await update.message.reply_text(
        f"Captured part #{len(buf)} ({len(text)} chars). Current total: {context.user_data['total_chars']} chars.",
        reply_markup=choice_keyboard(context.user_data["total_chars"])
    )
    return CHOICE_SCREEN

async def choice_screen_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "")
    if not text.strip():
        await update.message.reply_text("Empty message — nothing added.")
        return CHOICE_SCREEN

    buf: List[str] = context.user_data.setdefault("buffer", [])
    total = context.user_data.get("total_chars", 0)
    if total + len(text) > MAX_TOTAL_CHARS:
        await update.message.reply_text(f"⚠️ Cannot append; would exceed {MAX_TOTAL_CHARS} chars.")
        return CHOICE_SCREEN

    buf.append(text)
    context.user_data["total_chars"] = total + len(text)
    await update.message.reply_text(
        f"Appended part #{len(buf)} ({len(text)} chars). New total: {context.user_data['total_chars']} chars.",
        reply_markup=choice_keyboard(context.user_data["total_chars"])
    )
    return CHOICE_SCREEN

async def choice_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "do_more":
        await query.edit_message_text("➕ Send additional text now. When finished press ✅ Create File.")
        return CHOICE_SCREEN

    if data == "do_cancel":
        context.user_data.pop("buffer", None)
        context.user_data.pop("total_chars", None)
        try:
            await query.edit_message_text("✖️ Operation canceled. Buffer cleared.")
        except Exception:
            pass
        return ConversationHandler.END

    if data == "do_create":
        buf: List[str] = context.user_data.get("buffer", [])
        if not buf:
            await query.edit_message_text("No content captured. Send text first.")
            return AWAITING_FIRST_TEXT

        # flashy packaging animation
        try:
            await query.edit_message_text("⚙️ Packaging file...\nEncrypting payload : 0%")
        except Exception:
            pass
        for p in [10, 34, 57, 78, 92, 100]:
            await asyncio.sleep(0.12)
            try:
                await query.edit_message_text(f"⚙️ Packaging file...\nEncrypting payload : {p}%")
            except Exception:
                pass

        combined_text = "\n\n".join(buf)
        total_lines = len([ln for ln in combined_text.splitlines() if ln.strip() != ""])
        total_chars = len(combined_text)
        user = update.effective_user
        filename = f"HAX_{user.id}_{int(time.time())}.txt"
        file_format = "text/plain"

        header = build_rich_header(user, filename, total_lines, total_chars, file_format)
        footer = build_footer()
        file_content = header + combined_text + footer

        bio = io.BytesIO()
        bio.write(file_content.encode("utf-8"))
        bio.seek(0)

        await context.bot.send_document(
            chat_id=update.effective_chat.id,
            document=InputFile(bio, filename=filename),
            caption=f"✅ File created: `{filename}` — {total_lines} lines · {total_chars} chars",
            parse_mode="Markdown"
        )

        context.user_data.pop("buffer", None)
        context.user_data.pop("total_chars", None)
        try:
            await query.edit_message_text("✅ File created and sent. Session cleared.")
        except Exception:
            pass
        return ConversationHandler.END

    await query.edit_message_text("Unknown action.")
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("buffer", None)
    context.user_data.pop("total_chars", None)
    await update.message.reply_text("Operation canceled. Buffer cleared.")
    return ConversationHandler.END

# ------ Flask server (basic) ------

app = Flask(__name__)

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "time": datetime.utcnow().isoformat() + "Z"})

@app.route("/create", methods=["POST"])
def create_via_http():
    """
    Accept JSON:
    {
        "username": "alice",       # optional
        "user_id": 12345,          # optional
        "text": "the text to package"
    }
    Returns: text/plain body containing the packaged file content.
    """
    data = request.get_json(force=True, silent=True) or {}
    text = data.get("text", "")
    if not text:
        return jsonify({"error": "missing 'text' in JSON"}), 400

    username = data.get("username", "web_user")
    user_id = data.get("user_id", "")

    filename = f"WEB_HAX_{user_id or 'anon'}_{int(time.time())}.txt"
    combined_text = text
    total_lines = len([ln for ln in combined_text.splitlines() if ln.strip() != ""])
    total_chars = len(combined_text)
    # create a lightweight fake "user" object for header builder compatibility
    class FakeUser: pass
    fu = FakeUser()
    fu.username = username
    fu.id = user_id

    header = build_rich_header(fu, filename, total_lines, total_chars, "text/plain")
    footer = build_footer()
    file_content = header + combined_text + footer

    # Return plain text body so caller can download/save as file
    return Response(file_content, mimetype="text/plain")

def run_flask_in_thread():
    logger.info("Starting embedded Flask server on %s:%d ...", FLASK_HOST, FLASK_PORT)
    # run flask in a background thread (not using reloader)
    server_thread = threading.Thread(
        target=lambda: app.run(host=FLASK_HOST, port=FLASK_PORT, debug=False, use_reloader=False),
        daemon=True
    )
    server_thread.start()
    return server_thread

# ------ Main runner ------

def main():
    # start Flask server in background thread
    run_flask_in_thread()

    # build and run telegram bot (async Application)
    app_bot = Application.builder().token(BOT_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(create_file_entry_cb, pattern="^create_file$")],
        states={
            AWAITING_FIRST_TEXT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, initial_text_received)
            ],
            CHOICE_SCREEN: [
                CallbackQueryHandler(choice_callback_handler, pattern="^do_.*$"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, choice_screen_message_handler),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True,
    )

    app_bot.add_handler(CommandHandler("start", start))
    app_bot.add_handler(CallbackQueryHandler(help_cb, pattern="^help$"))
    app_bot.add_handler(conv_handler)

    logger.info("Bot running (press Ctrl+C to stop).")
    app_bot.run_polling()

if __name__ == "__main__":
    main()
