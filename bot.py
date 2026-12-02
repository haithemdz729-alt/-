import telebot
from telebot import types
import sqlite3
import datetime
import random
import time

# ================== الإعدادات الأساسية ==================
BOT_TOKEN = "9290199758:AAHPTP2ZOe5CqmeSSMmCdvOlwxXInrUy_LU"
OWNER_ID = 8478099489
OWNER_ID_2 = 9162090295  # <--- بدل هذا بآيدي المالك الثاني
DEFAULT_SUPPORT_LINK = "https://t.me/YourSupportUsername"
# ========================================================

bot = telebot.TeleBot(BOT_TOKEN)

# ================== قاعدة البيانات ==================
conn = sqlite3.connect('shop_bot.db', check_same_thread=False)
cursor = conn.cursor()

cursor.execute('''CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    points INTEGER DEFAULT 0,
    referred_by INTEGER DEFAULT NULL,
    is_banned INTEGER DEFAULT 0,
    last_gift INTEGER DEFAULT 0
)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS admins (user_id INTEGER PRIMARY KEY)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    price INTEGER,
    quantity INTEGER
)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    product_id INTEGER,
    product_name TEXT,
    price INTEGER,
    status TEXT DEFAULT 'pending',
    created_at TEXT
)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS force_channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_username TEXT,
    channel_link TEXT
)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)''')
conn.commit()

# ================== دوال مساعدة ==================
def ensure_user_exists(user_id, username="", full_name=""):
    """تسجيل المستخدم أوتوماتيكياً إذا ما كانش مسجل"""
    cursor.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,))
    if not cursor.fetchone():
        cursor.execute("INSERT INTO users (user_id, username, points) VALUES (?, ?, 0)", (user_id, username))
        conn.commit()

def is_admin(user_id):
    if user_id == OWNER_ID or user_id == OWNER_ID_2:
        return True
    cursor.execute("SELECT user_id FROM admins WHERE user_id=?", (user_id,))
    return cursor.fetchone() is not None

def is_owner(user_id):
    return user_id == OWNER_ID or user_id == OWNER_ID_2

def is_banned(user_id):
    cursor.execute("SELECT is_banned FROM users WHERE user_id=?", (user_id,))
    row = cursor.fetchone()
    return row is not None and row[0] == 1

def get_user_points(user_id):
    cursor.execute("SELECT points FROM users WHERE user_id=?", (user_id,))
    row = cursor.fetchone()
    return row[0] if row else 0

def update_points(user_id, amount):
    cursor.execute("UPDATE users SET points = points + ? WHERE user_id=?", (amount, user_id))
    conn.commit()

def get_setting(key, default=""):
    cursor.execute("SELECT value FROM settings WHERE key=?", (key,))
    row = cursor.fetchone()
    return row[0] if row else default

def set_setting(key, value):
    cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    conn.commit()

def check_subscription(user_id):
    cursor.execute("SELECT channel_username FROM force_channels")
    channels = cursor.fetchall()
    if not channels: return True
    for ch in channels:
        channel_username = ch[0]
        if "t.me/" in channel_username:
            channel_username = channel_username.split("t.me/")[-1].replace("/", "")
        else:
            channel_username = channel_username.replace("@", "")
        if not channel_username: continue
        try:
            member = bot.get_chat_member(f"@{channel_username}", user_id)
            if member.status in ['left', 'kicked']: return False
        except: return False
    return True

# ================== الأزرار ==================
def main_menu(user_id):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("👤 حسابي"),
        types.KeyboardButton("🔗 رابط الإحالة"),
        types.KeyboardButton("📞 تواصل مع الدعم"),
        types.KeyboardButton("🛍️ المتجر"),
        types.KeyboardButton("⭐ نقاطي"),
        types.KeyboardButton("🎁 الهدية الأسبوعية"),
        types.KeyboardButton("💸 تحويل نقاط"),
        types.KeyboardButton("🏆 عدد دعواتي"),
        types.KeyboardButton("🏠 الرئيسية")
    )
    if is_admin(user_id):
        markup.add(types.KeyboardButton("⚙️ لوحة التحكم"))
    return markup

def back_button():
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_main"))
    return markup

def check_sub_markup():
    markup = types.InlineKeyboardMarkup(row_width=1)
    cursor.execute("SELECT channel_username, channel_link FROM force_channels")
    channels = cursor.fetchall()
    for ch in channels:
        markup.add(types.InlineKeyboardButton(f"📢 القناة: {ch[0]}", url=ch[1]))
    markup.add(types.InlineKeyboardButton("✅ تحققت من الاشتراك", callback_data="check_sub"))
    return markup

def back_to_admin():
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back"))
    return markup

# ================== أوامر البوت ==================
@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    username = message.from_user.username or "بدون يوزر"
    full_name = message.from_user.full_name

    if is_banned(user_id):
        bot.send_message(user_id, "🚫 أنت محظور.")
        return

    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ اشتراك إجباري\n\nللدخول، اشترك في القنوات ثم اضغط (تحققت).", reply_markup=check_sub_markup())
        return

    args = message.text.split()
    referred_by = None
    if len(args) > 1:
        try: referred_by = int(args[1])
        except: pass

    ensure_user_exists(user_id, username, full_name)

    if referred_by and referred_by != user_id:
        # التحقق واش المستخدم جديد باش نعطيو النقطة للمحيل
        cursor.execute("SELECT referred_by FROM users WHERE user_id=?", (user_id,))
        current_ref = cursor.fetchone()
        if current_ref and current_ref[0] is None:
            cursor.execute("UPDATE users SET referred_by=? WHERE user_id=?", (referred_by, user_id))
            conn.commit()
            update_points(referred_by, 1)
            try: bot.send_message(referred_by, f"🎉 انضم شخص جديد عبر رابطك! +1 نقطة")
            except: pass

    try: bot.send_message(OWNER_ID, f"🆕 مستخدم جديد: {full_name} (@{username})\nID: {user_id}")
    except: pass

    welcome_text = get_setting("welcome_text", "مرحبا بك! اختر من القائمة:")
    bot.send_message(user_id, welcome_text, reply_markup=main_menu(user_id))

@bot.callback_query_handler(func=lambda call: call.data == "check_sub")
def check_sub_callback(call):
    if check_subscription(call.from_user.id):
        bot.answer_callback_query(call.id, "✅ تم التحقق!")
        bot.delete_message(call.message.chat.id, call.message.message_id)
        bot.send_message(call.from_user.id, "مرحبا بك!", reply_markup=main_menu(call.from_user.id))
    else:
        bot.answer_callback_query(call.id, "❌ لم تشترك!", show_alert=True)

@bot.callback_query_handler(func=lambda call: call.data == "back_main")
def back_main(call):
    bot.delete_message(call.message.chat.id, call.message.message_id)
    bot.send_message(call.from_user.id, "اختر من القائمة:", reply_markup=main_menu(call.from_user.id))

# ================== أزرار المستخدم ==================
@bot.message_handler(func=lambda m: m.text == "👤 حسابي")
def my_account(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return
    
    ensure_user_exists(user_id, message.from_user.username or "", message.from_user.full_name)
    
    cursor.execute("SELECT username, points FROM users WHERE user_id=?", (user_id,))
    user = cursor.fetchone()
    if user:
        cursor.execute("SELECT COUNT(*) FROM users WHERE referred_by=?", (user_id,))
        refs = cursor.fetchone()[0]
        text = f"👤 حسابك:\n\n🆔 الآيدي: {user_id}\n🔗 اليوزر: @{user[0]}\n⭐ النقاط: {user[1]}\n👥 الإحالات: {refs}"
        bot.send_message(user_id, text, reply_markup=back_button())

@bot.message_handler(func=lambda m: m.text == "🔗 رابط الإحالة")
def ref_link(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return
    bot_username = bot.get_me().username
    link = f"https://t.me/{bot_username}?start={user_id}"
    text = f"🔗 رابط الإحالة:\n\n{link}\n\n📌 كل شخص = 1 نقطة ✅"
    bot.send_message(user_id, text, reply_markup=back_button())

@bot.message_handler(func=lambda m: m.text == "🏆 عدد دعواتي")
def my_invites(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return
    ensure_user_exists(user_id)
    cursor.execute("SELECT COUNT(*) FROM users WHERE referred_by=?", (user_id,))
    invites = cursor.fetchone()[0]
    bot.send_message(user_id, f"🏆 عدد الدعوات: <b>{invites}</b>", reply_markup=back_button(), parse_mode='HTML')

@bot.message_handler(func=lambda m: m.text == "📞 تواصل مع الدعم")
def support(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return
    support_link = get_setting("support_link", DEFAULT_SUPPORT_LINK)
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("💬 الدعم", url=support_link))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_main"))
    bot.send_message(user_id, "📞 للتواصل:", reply_markup=markup)

@bot.message_handler(func=lambda m: m.text == "⭐ نقاطي")
def my_points(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return
    ensure_user_exists(user_id)
    points = get_user_points(user_id)
    bot.send_message(user_id, f"⭐ رصيدك: {points} نقطة", reply_markup=back_button())

# ================== الهدية الأسبوعية (مرة في الأسبوع فقط) ==================
@bot.message_handler(func=lambda m: m.text == "🎁 الهدية الأسبوعية")
def weekly_gift(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return

    ensure_user_exists(user_id)

    cursor.execute("SELECT last_gift FROM users WHERE user_id=?", (user_id,))
    row = cursor.fetchone()
    last_gift = row[0] if row and row[0] else 0
    now = int(time.time())

    # 604800 ثانية = 7 أيام
    if now - last_gift < 604800:
        remaining = 604800 - (now - last_gift)
        days = remaining // 86400
        hours = (remaining % 86400) // 3600
        minutes = (remaining % 3600) // 60
        bot.send_message(user_id, f"⏳ لقد أخذت هديتك هذا الأسبوع!\n\n⌛ يتبقى: {days} يوم و {hours} ساعة و {minutes} دقيقة")
        return

    gift_points = random.randint(1, 8)
    update_points(user_id, gift_points)
    cursor.execute("UPDATE users SET last_gift=? WHERE user_id=?", (now, user_id))
    conn.commit()

    bot.send_message(user_id, f"🎉 مبروك! هدية أسبوعية:\n\n⭐ +{gift_points} نقطة\n\n📅 عد بعد 7 أيام.", reply_markup=back_button())

# ================== تحويل النقاط ==================
@bot.message_handler(func=lambda m: m.text == "💸 تحويل نقاط")
def transfer_points(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return

    ensure_user_exists(user_id)

    fee = int(get_setting("transfer_fee", "5"))
    min_amount = int(get_setting("transfer_min", "5"))
    max_amount = int(get_setting("transfer_max", "10"))

    text = f"💸 تحويل النقاط\n\nرسوم: {fee} | أدنى: {min_amount} | أقصى: {max_amount}\n\n📝 أرسل آيدي المستلم:"
    msg = bot.send_message(user_id, text)
    bot.register_next_step_handler(msg, transfer_get_user, fee, min_amount, max_amount)

def transfer_get_user(message, fee, min_amount, max_amount):
    user_id = message.from_user.id
    try: to_user = int(message.text.strip())
    except:
        bot.send_message(user_id, "❌ أرسل آيدي صحيح."); return

    if to_user == user_id:
        bot.send_message(user_id, "❌ لا يمكنك التحويل لنفسك!"); return

    cursor.execute("SELECT * FROM users WHERE user_id=?", (to_user,))
    if not cursor.fetchone():
        bot.send_message(user_id, "❌ المستخدم غير مسجل!"); return

    msg = bot.send_message(user_id, f"📤 إلى: {to_user}\nأرسل عدد النقاط:")
    bot.register_next_step_handler(msg, transfer_execute, to_user, fee, min_amount, max_amount)

def transfer_execute(message, to_user, fee, min_amount, max_amount):
    user_id = message.from_user.id
    try: amount = int(message.text.strip())
    except:
        bot.send_message(user_id, "❌ أرسل رقم صحيح."); return

    if amount < min_amount:
        bot.send_message(user_id, f"❌ الأدنى {min_amount}."); return
    if amount > max_amount:
        bot.send_message(user_id, f"❌ الأقصى {max_amount}."); return

    user_points = get_user_points(user_id)
    total_needed = amount + fee
    if user_points < total_needed:
        bot.send_message(user_id, f"❌ رصيدك غير كافي. تحتاج {total_needed}."); return

    update_points(user_id, -total_needed)
    update_points(to_user, amount)

    bot.send_message(user_id, f"✅ تم التحويل!\n📤 {amount}\n💸 رسوم {fee}\n💰 رصيدك {get_user_points(user_id)}")
    try: bot.send_message(to_user, f"🎁 وصلك {amount} من {user_id}!")
    except: pass
    try: bot.send_message(OWNER_ID, f"💸 تحويل: {user_id} -> {to_user} | {amount}")
    except: pass

# ================== المتجر ==================
@bot.message_handler(func=lambda m: m.text == "🛍️ المتجر")
def shop(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return
    ensure_user_exists(user_id)
    points = get_user_points(user_id)
    cursor.execute("SELECT * FROM products WHERE quantity > 0")
    products = cursor.fetchall()
    text = f"🛒 المتجر\n\n💵 رصيدك: {points}\n\nاختر الجائزة:"
    markup = types.InlineKeyboardMarkup(row_width=1)
    if not products: text += "\n\n⚠️ لا توجد منتجات."
    for p in products:
        markup.add(types.InlineKeyboardButton(f"🎁 {p[1]} | ⭐ {p[2]} (متوفر: {p[3]})", callback_data=f"buy_{p[0]}"))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_main"))
    bot.send_message(user_id, text, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("buy_"))
def buy_product(call):
    product_id = int(call.data.split("_")[1])
    user_id = call.from_user.id
    ensure_user_exists(user_id)
    cursor.execute("SELECT * FROM products WHERE id=?", (product_id,))
    p = cursor.fetchone()
    if not p:
        bot.answer_callback_query(call.id, "❌ غير موجود!"); return
    points = get_user_points(user_id)
    if points < p[2]:
        bot.answer_callback_query(call.id, "❌ رصيدك غير كافي!"); return
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(types.InlineKeyboardButton("✅ نعم", callback_data=f"confirm_buy_{product_id}"),
               types.InlineKeyboardButton("❌ لا", callback_data="back_shop_menu"))
    bot.edit_message_text(f"❓ شراء: {p[1]} بـ {p[2]} نقطة؟", call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "back_shop_menu")
def back_shop_menu(call):
    shop(call.message)

@bot.callback_query_handler(func=lambda call: call.data.startswith("confirm_buy_"))
def confirm_buy(call):
    product_id = int(call.data.split("_")[2])
    user_id = call.from_user.id
    ensure_user_exists(user_id)
    cursor.execute("SELECT * FROM products WHERE id=?", (product_id,))
    p = cursor.fetchone()
    points = get_user_points(user_id)
    if points < p[2]:
        bot.answer_callback_query(call.id, "❌ رصيدك غير كافي!"); return
    if p[3] <= 0:
        bot.answer_callback_query(call.id, "❌ الكمية غير متوفرة!"); return
    update_points(user_id, -p[2])
    cursor.execute("UPDATE products SET quantity = quantity - 1 WHERE id=?", (product_id,))
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    cursor.execute("INSERT INTO orders (user_id, product_id, product_name, price, created_at) VALUES (?, ?, ?, ?, ?)", (user_id, product_id, p[1], p[2], now))
    order_id = cursor.lastrowid
    conn.commit()
    support_link = get_setting("support_link", DEFAULT_SUPPORT_LINK)
    
    admin_markup = types.InlineKeyboardMarkup(row_width=2)
    admin_markup.add(types.InlineKeyboardButton("✅ تم التنفيذ", callback_data=f"admin_complete_{order_id}"),
                     types.InlineKeyboardButton("❌ لم يتم", callback_data=f"admin_reject_{order_id}"))
    
    for owner in [OWNER_ID, OWNER_ID_2]:
        try: bot.send_message(owner, f"🛒 طلب #{order_id}\n👤 {user_id}\n📦 {p[1]}\n💰 {p[2]}\n🕐 {now}", reply_markup=admin_markup)
        except: pass
    
    user_markup = types.InlineKeyboardMarkup(row_width=1)
    user_markup.add(types.InlineKeyboardButton("📞 تواصل مع المالك", url=support_link),
                    types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_main"))
    bot.edit_message_text(f"✅ تم طلبك #{order_id}\n📦 {p[1]}\n💰 {p[2]}\n\n⚠️ تواصل مع المالك.", call.message.chat.id, call.message.message_id, reply_markup=user_markup)
    bot.answer_callback_query(call.id, "✅ تم الشراء!")

# ================== لوحة التحكم ==================
@bot.message_handler(func=lambda m: m.text == "⚙️ لوحة التحكم" and is_admin(m.from_user.id))
def admin_panel(message):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("📦 إدارة السلع", callback_data="admin_products"),
        types.InlineKeyboardButton("📢 قنوات الاشتراك", callback_data="admin_channels"),
        types.InlineKeyboardButton("👑 إدارة الآدمنز", callback_data="admin_admins"),
        types.InlineKeyboardButton("🚫 الحظر", callback_data="admin_ban"),
        types.InlineKeyboardButton("💰 إدارة النقاط", callback_data="admin_points_menu"),
        types.InlineKeyboardButton("✏️ تعديل الأزرار", callback_data="admin_buttons"),
        types.InlineKeyboardButton("📋 الطلبات المعلقة", callback_data="admin_orders"),
        types.InlineKeyboardButton("✅ الطلبات المنفذة", callback_data="admin_done_orders"),
        types.InlineKeyboardButton("✏️ تعديل الرسالة الرئيسية", callback_data="admin_welcome"),
        types.InlineKeyboardButton("📞 تعديل الدعم", callback_data="admin_support"),
        types.InlineKeyboardButton("⚙️ إعدادات الإحالة", callback_data="admin_ref_settings"),
        types.InlineKeyboardButton("💸 إعدادات التحويل", callback_data="admin_transfer_settings"),
        types.InlineKeyboardButton("📊 الإحصائيات", callback_data="admin_stats"),
        types.InlineKeyboardButton("📢 إذاعة رسالة", callback_data="admin_broadcast"),
        types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_main")
    )
    bot.send_message(message.chat.id, "⚙️ لوحة التحكم:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "admin_back")
def admin_back(call):
    admin_panel(call.message)

# --- إذاعة ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_broadcast")
def admin_broadcast(call):
    if not is_admin(call.from_user.id): return
    msg = bot.send_message(call.message.chat.id, "أرسل الرسالة:")
    bot.register_next_step_handler(msg, do_broadcast)

def do_broadcast(message):
    if not is_admin(message.from_user.id): return
    cursor.execute("SELECT user_id FROM users WHERE is_banned=0")
    users = cursor.fetchall()
    sent, failed = 0, 0
    status_msg = bot.send_message(message.chat.id, f"⏳ جاري الإرسال...")
    for u in users:
        try:
            bot.send_message(u[0], message.text); sent += 1
        except: failed += 1
        time.sleep(0.05)
    bot.edit_message_text(f"✅ أُرسلت: {sent}\n❌ فشلت: {failed}", message.chat.id, status_msg.message_id)

# --- إعدادات الإحالة ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_ref_settings")
def admin_ref_settings(call):
    if not is_admin(call.from_user.id): return
    current = get_setting("referral_points", "1")
    msg = bot.send_message(call.message.chat.id, f"⚙️ النقاط للإحالة: {current}\nأرسل الجديد:")
    bot.register_next_step_handler(msg, save_ref_points)

def save_ref_points(message):
    try:
        set_setting("referral_points", str(int(message.text)))
        bot.send_message(message.chat.id, "✅ تم.")
    except: bot.send_message(message.chat.id, "❌ أرسل رقم.")

# --- إعدادات التحويل ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_transfer_settings")
def admin_transfer_settings(call):
    if not is_owner(call.from_user.id):
        bot.answer_callback_query(call.id, "❌ للمالك فقط!", show_alert=True); return
    fee = get_setting("transfer_fee", "5")
    min_amount = get_setting("transfer_min", "5")
    max_amount = get_setting("transfer_max", "10")
    msg = bot.send_message(call.message.chat.id, f"💸 الحالي:\nرسوم {fee} | أدنى {min_amount} | أقصى {max_amount}\n\nأرسل الرسوم الجديدة:")
    bot.register_next_step_handler(msg, save_transfer_fee)

def save_transfer_fee(message):
    if not is_owner(message.from_user.id): return
    try:
        set_setting("transfer_fee", str(int(message.text)))
        msg = bot.send_message(message.chat.id, "✅ تم.\nأرسل الحد الأدنى:")
        bot.register_next_step_handler(msg, save_transfer_min)
    except: bot.send_message(message.chat.id, "❌ أرسل رقم.")

def save_transfer_min(message):
    if not is_owner(message.from_user.id): return
    try:
        set_setting("transfer_min", str(int(message.text)))
        msg = bot.send_message(message.chat.id, "✅ تم.\nأرسل الحد الأقصى:")
        bot.register_next_step_handler(msg, save_transfer_max)
    except: bot.send_message(message.chat.id, "❌ أرسل رقم.")

def save_transfer_max(message):
    if not is_owner(message.from_user.id): return
    try:
        set_setting("transfer_max", str(int(message.text)))
        bot.send_message(message.chat.id, "✅ تم حفظ الإعدادات.")
    except: bot.send_message(message.chat.id, "❌ أرسل رقم.")

# --- إدارة النقاط ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_points_menu")
def admin_points_menu(call):
    if not is_admin(call.from_user.id): return
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("➕ إضافة نقاط", callback_data="points_add_user"),
        types.InlineKeyboardButton("➖ خصم نقاط", callback_data="points_remove_user"),
        types.InlineKeyboardButton("🔄 تصفير الجميع", callback_data="points_reset_all"),
        types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back")
    )
    bot.edit_message_text("💰 إدارة النقاط:", call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "points_add_user")
def points_add_user(call):
    msg = bot.send_message(call.message.chat.id, "أرسل: الآيدي النقاط\nمثال: 123 50")
    bot.register_next_step_handler(msg, points_add_save)

def points_add_save(message):
    try:
        parts = message.text.split()
        update_points(int(parts[0]), int(parts[1]))
        bot.send_message(message.chat.id, "✅ تمت الإضافة.")
    except: bot.send_message(message.chat.id, "❌ صيغة خاطئة.")

@bot.callback_query_handler(func=lambda call: call.data == "points_remove_user")
def points_remove_user(call):
    msg = bot.send_message(call.message.chat.id, "أرسل: الآيدي النقاط\nمثال: 123 50")
    bot.register_next_step_handler(msg, points_remove_save)

def points_remove_save(message):
    try:
        parts = message.text.split()
        update_points(int(parts[0]), -int(parts[1]))
        bot.send_message(message.chat.id, "✅ تم الخصم.")
    except: bot.send_message(message.chat.id, "❌ صيغة خاطئة.")

@bot.callback_query_handler(func=lambda call: call.data == "points_reset_all")
def points_reset_all(call):
    if not is_owner(call.from_user.id):
        bot.answer_callback_query(call.id, "❌ للمالك فقط!", show_alert=True); return
    cursor.execute("UPDATE users SET points=0")
    conn.commit()
    bot.answer_callback_query(call.id, "✅ تم التصفير!")

# --- تعديل الأزرار ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_buttons")
def admin_buttons(call):
    if not is_admin(call.from_user.id): return
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("✏️ حسابي", callback_data="edit_btn_account"),
        types.InlineKeyboardButton("✏️ رابط الإحالة", callback_data="edit_btn_ref"),
        types.InlineKeyboardButton("✏️ الدعم", callback_data="edit_btn_support"),
        types.InlineKeyboardButton("✏️ المتجر", callback_data="edit_btn_shop"),
        types.InlineKeyboardButton("✏️ نقاطي", callback_data="edit_btn_points"),
        types.InlineKeyboardButton("✏️ الهدية", callback_data="edit_btn_gift"),
        types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back")
    )
    bot.edit_message_text("✏️ اختر الزر:", call.message.chat.id, call.message.message_id, reply_markup=markup)

def edit_button_flow(call, btn_key, default_btn):
    msg = bot.send_message(call.message.chat.id, f"أرسل الاسم الجديد:\nالحالي: {get_setting(btn_key, default_btn)}")
    bot.register_next_step_handler(msg, save_btn_name, btn_key)

def save_btn_name(message, btn_key):
    set_setting(btn_key, message.text)
    bot.send_message(message.chat.id, "✅ تم التحديث.")

@bot.callback_query_handler(func=lambda call: call.data == "edit_btn_account")
def edit_btn_account(call): edit_button_flow(call, "btn_account", "👤 حسابي")
@bot.callback_query_handler(func=lambda call: call.data == "edit_btn_ref")
def edit_btn_ref(call): edit_button_flow(call, "btn_ref", "🔗 رابط الإحالة")
@bot.callback_query_handler(func=lambda call: call.data == "edit_btn_support")
def edit_btn_support(call): edit_button_flow(call, "btn_support", "📞 تواصل مع الدعم")
@bot.callback_query_handler(func=lambda call: call.data == "edit_btn_shop")
def edit_btn_shop(call): edit_button_flow(call, "btn_shop", "🛍️ المتجر")
@bot.callback_query_handler(func=lambda call: call.data == "edit_btn_points")
def edit_btn_points(call): edit_button_flow(call, "btn_points", "⭐ نقاطي")
@bot.callback_query_handler(func=lambda call: call.data == "edit_btn_gift")
def edit_btn_gift(call): edit_button_flow(call, "btn_gift", "🎁 الهدية الأسبوعية")

# --- إدارة السلع ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_products")
def admin_products(call):
    if not is_admin(call.from_user.id): return
    cursor.execute("SELECT * FROM products")
    prods = cursor.fetchall()
    text = "📦 إدارة السلع:\n\n"
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton("➕ إضافة سلعة", callback_data="add_product"))
    for p in prods:
        text += f"🔹 {p[1]} | {p[2]} | {p[3]}\n"
        markup.add(types.InlineKeyboardButton(f"🗑️ حذف {p[1]}", callback_data=f"del_prod_{p[0]}"))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back"))
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "add_product")
def add_product(call):
    msg = bot.send_message(call.message.chat.id, "أرسل اسم السلعة:")
    bot.register_next_step_handler(msg, add_product_price)

def add_product_price(message):
    name = message.text
    msg = bot.send_message(message.chat.id, "أرسل السعر:")
    bot.register_next_step_handler(msg, add_product_qty, name)

def add_product_qty(message, name):
    try: price = int(message.text)
    except:
        bot.send_message(message.chat.id, "❌ أرسل رقم."); return
    msg = bot.send_message(message.chat.id, "أرسل الكمية:")
    bot.register_next_step_handler(msg, save_product, name, price)

def save_product(message, name, price):
    try: qty = int(message.text)
    except:
        bot.send_message(message.chat.id, "❌ أرسل رقم."); return
    cursor.execute("INSERT INTO products (name, price, quantity) VALUES (?, ?, ?)", (name, price, qty))
    conn.commit()
    bot.send_message(message.chat.id, f"✅ أضيفت: {name}")

@bot.callback_query_handler(func=lambda call: call.data.startswith("del_prod_"))
def del_product(call):
    pid = int(call.data.split("_")[2])
    cursor.execute("DELETE FROM products WHERE id=?", (pid,))
    conn.commit()
    bot.answer_callback_query(call.id, "✅ تم الحذف!")
    admin_products(call)

# --- إدارة القنوات ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_channels")
def admin_channels(call):
    if not is_admin(call.from_user.id): return
    cursor.execute("SELECT * FROM force_channels")
    channels = cursor.fetchall()
    text = "📢 القنوات:\n\n"
    markup = types.InlineKeyboardMarkup(row_width=1)
    if not channels: text += "⚠️ لا توجد قنوات."
    for ch in channels:
        text += f"🔹 @{ch[1]}\n"
        markup.add(types.InlineKeyboardButton(f"🗑️ حذف @{ch[1]}", callback_data=f"del_ch_{ch[0]}"))
    markup.add(types.InlineKeyboardButton("➕ إضافة قناة", callback_data="add_channel"))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back"))
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "add_channel")
def add_channel(call):
    msg = bot.send_message(call.message.chat.id, "أرسل معرف القناة (@MyChannel):")
    bot.register_next_step_handler(msg, add_channel_link)

def add_channel_link(message):
    text = message.text.strip()
    if "t.me/" in text: username = text.split("t.me/")[-1].replace("/", "")
    else: username = text.replace("@", "")
    msg = bot.send_message(message.chat.id, "أرسل رابط القناة:")
    bot.register_next_step_handler(msg, save_channel, username)

def save_channel(message, username):
    link = message.text
    cursor.execute("INSERT INTO force_channels (channel_username, channel_link) VALUES (?, ?)", (username, link))
    conn.commit()
    bot.send_message(message.chat.id, f"✅ أضيفت @{username}!")

@bot.callback_query_handler(func=lambda call: call.data.startswith("del_ch_"))
def del_channel(call):
    ch_id = int(call.data.split("_")[2])
    cursor.execute("DELETE FROM force_channels WHERE id=?", (ch_id,))
    conn.commit()
    bot.answer_callback_query(call.id, "✅ تم الحذف!")
    admin_channels(call)

# --- إدارة الآدمنز ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_admins")
def admin_admins(call):
    if not is_owner(call.from_user.id):
        bot.answer_callback_query(call.id, "❌ للمالك فقط!", show_alert=True); return
    cursor.execute("SELECT user_id FROM admins")
    admins = cursor.fetchall()
    text = "👑 الإداريون:\n\n"
    markup = types.InlineKeyboardMarkup(row_width=1)
    for a in admins:
        text += f"🔹 {a[0]}\n"
        if a[0] != OWNER_ID and a[0] != OWNER_ID_2:
            markup.add(types.InlineKeyboardButton(f"🗑️ تنحية {a[0]}", callback_data=f"del_admin_{a[0]}"))
    markup.add(types.InlineKeyboardButton("➕ رفع آدمن", callback_data="add_admin"))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back"))
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "add_admin")
def add_admin(call):
    if not is_owner(call.from_user.id): return
    msg = bot.send_message(call.message.chat.id, "أرسل آيدي المستخدم:")
    bot.register_next_step_handler(msg, save_admin)

def save_admin(message):
    try: uid = int(message.text)
    except:
        bot.send_message(message.chat.id, "❌ أرسل آيدي صحيح."); return
    cursor.execute("INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (uid,))
    conn.commit()
    bot.send_message(message.chat.id, f"✅ تم رفع {uid}.")

@bot.callback_query_handler(func=lambda call: call.data.startswith("del_admin_"))
def del_admin(call):
    uid = int(call.data.split("_")[2])
    cursor.execute("DELETE FROM admins WHERE user_id=?", (uid,))
    conn.commit()
    bot.answer_callback_query(call.id, "✅ تم!")
    admin_admins(call)

# --- الحظر ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_ban")
def admin_ban_menu(call):
    if not is_owner(call.from_user.id):
        bot.answer_callback_query(call.id, "❌ للمالك فقط!", show_alert=True); return
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("🚫 حظر", callback_data="ban_user"),
        types.InlineKeyboardButton("✅ رفع الحظر", callback_data="unban_user"),
        types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back")
    )
    bot.edit_message_text("🚫 الحظر:", call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "ban_user")
def ban_user_prompt(call):
    msg = bot.send_message(call.message.chat.id, "أرسل آيدي المستخدم:")
    bot.register_next_step_handler(msg, ban_user_save)

def ban_user_save(message):
    try: uid = int(message.text)
    except:
        bot.send_message(message.chat.id, "❌ آيدي خاطئ."); return
    cursor.execute("UPDATE users SET is_banned=1 WHERE user_id=?", (uid,))
    conn.commit()
    bot.send_message(message.chat.id, f"🚫 حظر {uid}.")

@bot.callback_query_handler(func=lambda call: call.data == "unban_user")
def unban_user_prompt(call):
    msg = bot.send_message(call.message.chat.id, "أرسل آيدي المستخدم:")
    bot.register_next_step_handler(msg, unban_user_save)

def unban_user_save(message):
    try: uid = int(message.text)
    except:
        bot.send_message(message.chat.id, "❌ آيدي خاطئ."); return
    cursor.execute("UPDATE users SET is_banned=0 WHERE user_id=?", (uid,))
    conn.commit()
    bot.send_message(message.chat.id, f"✅ رُفع الحظر عن {uid}.")

# --- الطلبات ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_orders")
def admin_orders(call):
    if not is_admin(call.from_user.id): return
    cursor.execute("SELECT * FROM orders WHERE status='pending'")
    orders = cursor.fetchall()
    markup = types.InlineKeyboardMarkup(row_width=1)
    text = "📋 الطلبات المعلقة:\n\n"
    if not orders: text += "لا يوجد."
    for o in orders:
        text += f"🔢 #{o[0]} | 👤 {o[1]} | 📦 {o[3]} | 💰 {o[4]}\n"
        markup.add(types.InlineKeyboardButton(f"✅ #{o[0]}", callback_data=f"admin_complete_{o[0]}"),
                   types.InlineKeyboardButton(f"❌ #{o[0]}", callback_data=f"admin_reject_{o[0]}"))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back"))
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "admin_done_orders")
def admin_done_orders(call):
    if not is_admin(call.from_user.id): return
    cursor.execute("SELECT * FROM orders WHERE status='completed'")
    orders = cursor.fetchall()
    text = "✅ المنفذة:\n\n"
    for o in orders:
        text += f"🔢 #{o[0]} | {o[3]} | {o[4]} | {o[6]}\n"
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back"))
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_complete_"))
def complete_order(call):
    order_id = int(call.data.split("_")[2])
    cursor.execute("SELECT * FROM orders WHERE id=?", (order_id,))
    o = cursor.fetchone()
    cursor.execute("UPDATE orders SET status='completed' WHERE id=?", (order_id,))
    conn.commit()
    support_link = get_setting("support_link", DEFAULT_SUPPORT_LINK)
    bot.send_message(o[1], f"✅ تم طلبك #{order_id}!\n📦 {o[3]}", reply_markup=types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("📞 تواصل", url=support_link)))
    bot.answer_callback_query(call.id, "✅!")
    admin_orders(call)

@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_reject_"))
def reject_order(call):
    order_id = int(call.data.split("_")[2])
    cursor.execute("SELECT * FROM orders WHERE id=?", (order_id,))
    o = cursor.fetchone()
    update_points(o[1], o[4])
    cursor.execute("UPDATE orders SET status='rejected' WHERE id=?", (order_id,))
    conn.commit()
    bot.send_message(o[1], f"❌ لم يتم #{order_id}.\nأرجعنا {o[4]} نقطة.")
    bot.answer_callback_query(call.id, "❌!")
    admin_orders(call)

# --- الإعدادات ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_welcome")
def admin_welcome(call):
    if not is_admin(call.from_user.id): return
    msg = bot.send_message(call.message.chat.id, "أرسل النص الجديد للترحيب:")
    bot.register_next_step_handler(msg, save_welcome)

def save_welcome(message):
    set_setting("welcome_text", message.text)
    bot.send_message(message.chat.id, "✅!")

@bot.callback_query_handler(func=lambda call: call.data == "admin_support")
def edit_support(call):
    if not is_admin(call.from_user.id): return
    msg = bot.send_message(call.message.chat.id, "أرسل رابط الدعم:")
    bot.register_next_step_handler(msg, save_support)

def save_support(message):
    set_setting("support_link", message.text)
    bot.send_message(message.chat.id, "✅!")

@bot.callback_query_handler(func=lambda call: call.data == "admin_stats")
def admin_stats(call):
    if not is_admin(call.from_user.id): return
    cursor.execute("SELECT COUNT(*) FROM users")
    users = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM orders")
    orders = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM orders WHERE status='pending'")
    pending = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM orders WHERE status='completed'")
    delivered = cursor.fetchone()[0]
    text = f"📊 الإحصائيات:\n\n👥 {users}\n🛒 {orders}\n⏳ {pending}\n✅ {delivered}"
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=back_to_admin())

@bot.message_handler(func=lambda m: m.text == "🏠 الرئيسية")
def back_main_menu(message):
    welcome_text = get_setting("welcome_text", "مرحبا!")
    bot.send_message(message.from_user.id, welcome_text, reply_markup=main_menu(message.from_user.id))
  main()   # ✅ مباشرة، بدون if __name__ == "__main__"
