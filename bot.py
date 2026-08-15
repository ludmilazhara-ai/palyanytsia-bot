import os
import sqlite3
from datetime import datetime, timedelta, timezone
from telegram.ext import (
    Application,
    MessageHandler,
    ContextTypes,
    filters,
)

BOT_TOKEN = os.getenv("BOT_TOKEN")

# Захищені теми
PROTECTED_TOPICS = {
    None,   # Правила групи (General topic)
    12595,  # Наші ресурси в Facebook
    5760,   # Відгуки та перевірка
    5745,   # Шукаю роботу
}

DELETE_AFTER_DAYS = 14

conn = sqlite3.connect("messages.db", check_same_thread=False)
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS messages (
    message_id INTEGER,
    chat_id INTEGER,
    topic_id INTEGER,
    created_at TEXT
)
""")
conn.commit()


async def save_message(update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message

    if not msg:
        return

    topic_id = getattr(msg, "message_thread_id", None)

    cur.execute(
        """
        INSERT INTO messages
        (message_id, chat_id, topic_id, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (
            msg.message_id,
            msg.chat_id,
            topic_id,
            datetime.now(timezone.utc).isoformat()
        )
    )
    conn.commit()


async def cleanup(context: ContextTypes.DEFAULT_TYPE):
    limit = datetime.now(timezone.utc) - timedelta(days=DELETE_AFTER_DAYS)

    rows = cur.execute("""
        SELECT rowid, message_id, chat_id, topic_id, created_at
        FROM messages
    """).fetchall()

    for row in rows:
        rowid, message_id, chat_id, topic_id, created_at = row

        created = datetime.fromisoformat(created_at)

        if created > limit:
            continue

        if topic_id in PROTECTED_TOPICS:
            continue

        try:
            await context.bot.delete_message(
                chat_id=chat_id,
                message_id=message_id
            )
        except Exception:
            pass

        cur.execute(
            "DELETE FROM messages WHERE rowid=?",
            (rowid,)
        )

    conn.commit()


def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(
        MessageHandler(filters.ALL, save_message)
    )

    job_queue = app.job_queue

    job_queue.run_repeating(
        cleanup,
        interval=3600,      # щогодини
        first=60
    )

    print("Palyanytsia Bot started")

    app.run_polling()


if __name__ == "__main__":
    main()