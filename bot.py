import asyncio
import os
import threading
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

try:
    from dotenv import load_dotenv
    load_dotenv(override=False)
except ImportError:
    pass

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0") or "0")

# --- Flask для Render ---
web_app = Flask(__name__)

@web_app.route("/")
@web_app.route("/health")
def health():
    return "OK", 200

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    web_app.run(host="0.0.0.0", port=port, use_reloader=False)

# --- Товары и цены ---
PRODUCTS = {
    "cert": {
        "name": "Сертификат",
        "prices": {
            "1y": "1 год — 500 ₽",
        },
    },
    "swift": {
        "name": "Swift IOS 16-27.2.1",
        "prices": {
            "1d": "1 день — 100 ₽",
            "3d": "3 дня — 200 ₽",
            "5d": "5 дней — 350 ₽",
            "7d": "7 дней — 500 ₽",
            "15d": "15 дней — 700 ₽",
            "30d": "1 месяц — 1200 ₽",
        },
    },
}

user_state = {}


def main_menu():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Сертификат", callback_data="product:cert"),
            InlineKeyboardButton("Swift IOS 16-27.2.1", callback_data="product:swift"),
        ]
    ])


def terms_menu(product_key: str):
    prices = PRODUCTS[product_key]["prices"]
    buttons = [
        [InlineKeyboardButton(label, callback_data=f"term:{product_key}:{term}")]
        for term, label in prices.items()
    ]
    buttons.append([InlineKeyboardButton("⬅ Назад", callback_data="back:start")])
    return InlineKeyboardMarkup(buttons)


def pay_menu(product_key: str, term: str):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Оплатить", callback_data=f"pay:{product_key}:{term}")],
        [InlineKeyboardButton("⬅ Назад", callback_data=f"product:{product_key}")],
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Выберите товар:", reply_markup=main_menu())


async def my_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Ваш ID: {update.effective_user.id}")


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    uid = query.from_user.id

    if data == "back:start":
        await query.edit_message_text("Выберите товар:", reply_markup=main_menu())
        return

    if data.startswith("product:"):
        product_key = data.split(":")[1]
        user_state.setdefault(uid, {})["product"] = product_key
        await query.edit_message_text(
            f"{PRODUCTS[product_key]['name']}\nВыберите срок:",
            reply_markup=terms_menu(product_key),
        )
        return

    if data.startswith("term:"):
        _, product_key, term = data.split(":")
        user_state.setdefault(uid, {})["term"] = term
        label = PRODUCTS[product_key]["prices"][term]
        await query.edit_message_text(
            f"{PRODUCTS[product_key]['name']}\n{label}\n\nНажмите «Оплатить».",
            reply_markup=pay_menu(product_key, term),
        )
        return

    if data.startswith("pay:"):
        _, product_key, term = data.split(":")
        product_name = PRODUCTS[product_key]["name"]
        label = PRODUCTS[product_key]["prices"][term]
        username = query.from_user.username or "без username"

        order_text = (
            f"🧾 Новый заказ\n"
            f"Пользователь: @{username} (ID: {uid})\n"
            f"Товар: {product_name}\n"
            f"Срок: {label}"
        )

        await query.edit_message_text(
            "Заказ принят ✅\nС вами свяжется администратор для оплаты."
        )

        if ADMIN_ID:
            try:
                await context.bot.send_message(chat_id=ADMIN_ID, text=order_text)
            except Exception:
                pass
        return


def main():
    threading.Thread(target=run_flask, daemon=True).start()

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("id", my_id))
    app.add_handler(CallbackQueryHandler(on_callback))
    print("Бот запущен...")
    app.run_polling()


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    main()
