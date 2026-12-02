import os
import threading
from flask import Flask

app = Flask(__name__)


@app.route('/')
@app.route('/health')
def health():
    return "Bot is running", 200


_bot_started = False
_bot_lock = threading.Lock()


def run_bot():
    print("🔄 محاولة تشغيل البوت...")
    try:
        import bot
        print("✅ البوت اشتغل بنجاح!")
    except Exception as e:
        print(f"❌ خطأ في تشغيل البوت: {type(e).__name__}: {e}")


def start_bot_once():
    global _bot_started
    with _bot_lock:
        if _bot_started:
            return
        _bot_started = True
    t = threading.Thread(target=run_bot, daemon=True, name="bot-thread")
    t.start()
    print("🚀 تم إطلاق thread البوت")


start_bot_once()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, use_reloader=False)
