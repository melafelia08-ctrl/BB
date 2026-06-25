import telebot
from telebot import types
import sqlite3
import logging
import time

# --- CONFIGURATION ---
TOKEN = "8217841082:AAH6Ju6FlJbudPxsjvRBTeKH5WPZsoPy3Uw"
ADMIN_IDS = [8502412097] # Added your ID from the original script
CHANNELS = [
    {"name": "TEAM RVZ", "username": "@TEAM_RVZ"},
    {"name": "Sodohuyall0", "username": "@sodohuyall0"}
]

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect("bot_data.db", check_same_thread=False)
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    cur.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
    conn.commit()
    return conn

db = init_db()

def add_user(user_id):
    cur = db.cursor()
    cur.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
    db.commit()

def get_all_users():
    cur = db.cursor()
    cur.execute("SELECT user_id FROM users")
    return [row[0] for row in cur.fetchall()]

def set_latest_file(file_id):
    cur = db.cursor()
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", ("latest_file", file_id))
    db.commit()

def get_latest_file():
    cur = db.cursor()
    cur.execute("SELECT value FROM settings WHERE key = 'latest_file'")
    res = cur.fetchone()
    return res[0] if res else None

# --- BOT INSTANCE ---
bot = telebot.TeleBot(TOKEN, parse_mode="HTML")

# --- UTILS ---
def is_admin(user_id):
    return user_id in ADMIN_IDS

def check_membership(user_id):
    try:
        for ch in CHANNELS:
            status = bot.get_chat_member(ch['username'], user_id).status
            if status not in ["member", "administrator", "creator"]:
                return False
        return True
    except Exception as e:
        logging.error(f"Membership check failed: {e}")
        return False

# --- UI COMPONENTS ---
def start_markup():
    markup = types.InlineKeyboardMarkup(row_width=1)
    for ch in CHANNELS:
        markup.add(types.InlineKeyboardButton(f"🚀 Join {ch['name']}", url=f"https://t.me/{ch['username'][1:]}"))
    markup.add(types.InlineKeyboardButton("🔓 Unlock File", callback_data="check_and_claim"))
    return markup

# --- HANDLERS ---

@bot.message_handler(commands=['start'])
def handle_start(message):
    add_user(message.from_user.id)
    welcome_text = (
        f"<b>👋 Welcome, {message.from_user.first_name}!</b>\n\n"
        "To access the exclusive files, you must be a member of our channels.\n\n"
        "<i>Click the buttons below to join and then verify.</i>"
    )
    bot.send_message(message.chat.id, welcome_text, reply_markup=start_markup())

@bot.callback_query_handler(func=lambda call: call.data == "check_and_claim")
def handle_claim(call):
    user_id = call.from_user.id
    if check_membership(user_id):
        file_id = get_latest_file()
        if file_id:
            bot.answer_callback_query(call.id, "✅ Access Granted!")
            bot.send_document(
                call.message.chat.id, 
                file_id, 
                caption="<b>💎 Your File is Ready!</b>\n\n<i>Thank you for supporting us.</i>",
                parse_mode="HTML"
            )
        else:
            bot.answer_callback_query(call.id, "⚠️ No file uploaded yet.", show_alert=True)
    else:
        bot.answer_callback_query(call.id, "❌ Join all channels first!", show_alert=True)
        bot.edit_message_text(
            "<b>❌ Membership Required</b>\n\nIt seems you haven't joined all channels yet. Please join them to continue.",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=start_markup()
        )

# --- ADMIN COMMANDS ---

@bot.message_handler(commands=['admin'])
def handle_admin(message):
    if not is_admin(message.from_user.id): return
    
    stats = len(get_all_users())
    admin_text = (
        "<b>🛠 Admin Control Panel</b>\n\n"
        f"👥 Total Users: <code>{stats}</code>\n"
        "📂 Latest File: " + ("<code>Set</code>" if get_latest_file() else "<code>Not Set</code>") + "\n\n"
        "<b>Commands:</b>\n"
        "• Send a Document to update the file.\n"
        "• <code>/broadcast [text]</code> to message everyone."
    )
    bot.reply_to(message, admin_text)

@bot.message_handler(content_types=['document'])
def handle_upload(message):
    if not is_admin(message.from_user.id): return
    
    file_id = message.document.file_id
    set_latest_file(file_id)
    bot.reply_to(message, "<b>✅ File Updated Successfully!</b>\nAll users will now receive this file.")

@bot.message_handler(commands=['broadcast'])
def handle_broadcast(message):
    if not is_admin(message.from_user.id): return
    
    msg_text = message.text.replace('/broadcast', '').strip()
    if not msg_text:
        bot.reply_to(message, "❌ Usage: <code>/broadcast Hello Users!</code>")
        return
    
    users = get_all_users()
    sent = 0
    failed = 0
    
    progress_msg = bot.send_message(message.chat.id, f"<b>📡 Broadcasting...</b> (0/{len(users)})")
    
    for user_id in users:
        try:
            bot.send_message(user_id, f"<b>📢 Announcement</b>\n\n{msg_text}")
            sent += 1
        except:
            failed += 1
        
        # Update progress every 10 users to avoid rate limits
        if (sent + failed) % 10 == 0:
            try:
                bot.edit_message_text(f"<b>📡 Broadcasting...</b> ({sent + failed}/{len(users)})", message.chat.id, progress_msg.message_id)
            except: pass
            
    bot.edit_message_text(f"<b>✅ Broadcast Finished!</b>\n\n🚀 Sent: {sent}\n❌ Failed: {failed}", message.chat.id, progress_msg.message_id)

# --- START BOT ---
if __name__ == "__main__":
    print("--- Pro Bot Started ---")
    bot.infinity_polling()
