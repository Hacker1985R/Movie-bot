import os
import json
import re
import threading
import telebot
from telebot import types
import difflib
from keep_alive import keep_alive

# --- SECURITY: Environment Variables se load ---
# Code mein koi token ya ID nahi dikhegi
API_TOKEN = os.environ.get("BOT_TOKEN")
ADMIN_ID_RAW = os.environ.get("ADMIN_ID")

if not API_TOKEN or not ADMIN_ID_RAW:
    print("❌ ERROR: BOT_TOKEN ya ADMIN_ID Render settings me nahi mila!")
    # Render ko crash hone se bachane ke liye exit nahi karenge, par bot polling nahi karega
else:
    ADMIN_ID = int(ADMIN_ID_RAW)
    bot = telebot.TeleBot(API_TOKEN)

# --- Files setup ---
DB_FILE = 'database.json'
REQ_FILE = 'requests.json'
AUTO_DELETE_SECONDS = 120  # 2 Minutes

def load_db():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, 'r') as f: return json.load(f)
    return {"movie": {}, "anime": {}, "webseries": {}}

def save_db(data):
    with open(DB_FILE, 'w') as f: json.dump(data, f, indent=4)

def load_reqs():
    if os.path.exists(REQ_FILE):
        with open(REQ_FILE, 'r') as f: return json.load(f)
    return []

def save_reqs(data):
    with open(REQ_FILE, 'w') as f: json.dump(data, f, indent=4)

db = load_db()
requests_db = load_reqs()

# --- Auto-delete helper ---
def schedule_delete(chat_id, message_id, delay=AUTO_DELETE_SECONDS):
    def _del():
        try:
            bot.delete_message(chat_id, message_id)
        except:
            pass
    t = threading.Timer(delay, _del)
    t.daemon = True
    t.start()

# --- Handlers ---
@bot.message_handler(commands=['start'])
def start(message):
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn1 = types.InlineKeyboardButton("🎬 Movies", callback_data="help_movie")
    btn2 = types.InlineKeyboardButton("⛩️ Anime", callback_data="help_anime")
    btn3 = types.InlineKeyboardButton("📺 Series", callback_data="help_series")
    btn4 = types.InlineKeyboardButton("📩 Request", callback_data="help_req")
    markup.add(btn1, btn2, btn3, btn4)
    
    welcome_text = (
        f"✨ *Premium Movie Radar*\n\n"
        f"Hello *{message.from_user.first_name}*,\n"
        "Main aapka personal entertainment assistant hoon."
    )
    bot.send_message(message.chat.id, welcome_text, parse_mode="Markdown", reply_markup=markup)

@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if message.from_user.id == ADMIN_ID:
        text = "🛠 *ADMIN PANEL*\n\n`/add movie | name | link`\n`/del movie | name`\n`/requests`"
        bot.reply_to(message, text, parse_mode="Markdown")
    else:
        bot.reply_to(message, "🚫 Access Denied.")

@bot.message_handler(commands=['movie', 'anime', 'webseries'])
def search(message):
    cmd = message.text.split()[0][1:].lower()
    query = message.text.replace(f'/{cmd} ', '').strip().lower()

    if len(query) < 2:
        bot.reply_to(message, "✏️ Kam se kam 2 letters likho.")
        return

    found_key = query if query in db[cmd] else None
    if not found_key:
        all_names = list(db[cmd].keys())
        matches = difflib.get_close_matches(query, all_names, n=1, cutoff=0.5)
        if matches: found_key = matches[0]

    if found_key:
        data = db[cmd][found_key]
        raw_link = data.get('link', '')
        photo = data.get('photo', '')
        
        markup = types.InlineKeyboardMarkup()
        urls = re.findall(r'https?://\S+', raw_link)
        
        if urls:
            for i, u in enumerate(urls):
                markup.add(types.InlineKeyboardButton(f"📥 Link {i+1}", url=u))
        
        caption = f"🌟 *{data.get('display_name', found_key.upper())}*"
        
        if photo:
            sent = bot.send_photo(message.chat.id, photo, caption=caption, reply_markup=markup, parse_mode="Markdown")
        else:
            sent = bot.send_message(message.chat.id, caption, reply_markup=markup, parse_mode="Markdown")
            
        if message.from_user.id != ADMIN_ID:
            schedule_delete(sent.chat.id, sent.message_id)
    else:
        bot.reply_to(message, "❌ Nahi mili. Use `/request name` to ask admin.")

@bot.message_handler(commands=['add'])
def add_content(message):
    if message.from_user.id == ADMIN_ID:
        try:
            parts = message.text.split('|')
            cat = parts[0].replace('/add','').strip().lower()
            name = parts[1].strip()
            link = parts[2].strip()
            
            if cat not in db: db[cat] = {}
            db[cat][name.lower()] = {"display_name": name, "link": link, "photo": ""}
            save_db(db)
            bot.reply_to(message, f"✅ Added: {name}")
        except:
            bot.reply_to(message, "Format: `/add movie | Name | Link`")

@bot.message_handler(commands=['request'])
def request_movie(message):
    query = message.text.replace('/request', '').strip()
    if query:
        requests_db.append({"user": message.from_user.first_name, "movie": query})
        save_reqs(requests_db)
        bot.reply_to(message, "✅ Request sent to admin!")
        bot.send_message(ADMIN_ID, f"📩 New Request: {query} from {message.from_user.first_name}")

@bot.callback_query_handler(func=lambda call: True)
def cb(call):
    msgs = {"help_movie": "Search movies using /movie name", "help_anime": "Search anime using /anime name"}
    if call.data in msgs:
        bot.answer_callback_query(call.id, msgs[call.data], show_alert=True)

# --- Main Loop ---
if __name__ == '__main__':
    keep_alive() # Flask server start karega UptimeRobot ke liye
    print("🚀 Bot is starting...")
    try:
        bot.infinity_polling(timeout=10, long_polling_timeout=5)
    except Exception as e:
        print(f"Error: {e}")
