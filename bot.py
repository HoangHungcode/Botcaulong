import json, os, datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes
)
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("TOKEN")
DATA_FILE = "data.json"

# Load hoặc tạo dữ liệu
if os.path.exists(DATA_FILE):
    with open(DATA_FILE, "r") as f:
        data = json.load(f)
else:
    data = {"weeks": {}}

def save_data():
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

def get_week_key():
    today = datetime.date.today()
    year, week, _ = today.isocalendar()
    return f"{year}-W{week}"

# --- START ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Chào mừng! Admin dùng /make, thành viên dùng /ld.")

# --- MAKE LỊCH ---
async def make(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [[InlineKeyboardButton(day, callback_data=f"day:{day}") 
                 for day in ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Chọn ngày đánh cầu:", reply_markup=reply_markup)

# --- CALLBACK ---
async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data_query = query.data

    if data_query.startswith("day:"):
        day = data_query.split(":")[1]
        context.user_data['day'] = day
        # tạo lựa chọn giờ bắt đầu
        hours = [f"{h:02d}:00" for h in range(7, 23)]
        keyboard = [[InlineKeyboardButton(h, callback_data=f"start:{h}")] for h in hours]
        await query.message.reply_text("Chọn giờ bắt đầu:", reply_markup=InlineKeyboardMarkup(keyboard))

    elif data_query.startswith("start:"):
        start_time = data_query.split(":")[1]
        context.user_data['start'] = start_time
        # tạo lựa chọn giờ kết thúc
        start_hour = int(start_time.split(":")[0]) + 1
        hours = [f"{h:02d}:00" for h in range(start_hour, 24)]
        keyboard = [[InlineKeyboardButton(h, callback_data=f"end:{h}")] for h in hours]
        await query.message.reply_text("Chọn giờ kết thúc:", reply_markup=InlineKeyboardMarkup(keyboard))

    elif data_query.startswith("end:"):
        end_time = data_query.split(":")[1]
        context.user_data['end'] = end_time
        week_key = get_week_key()
        if week_key not in data["weeks"]:
            data["weeks"][week_key] = {"admin_id": query.from_user.id, "schedule": []}

        day = context.user_data['day']
        start = context.user_data['start']
        end = context.user_data['end']

        # Thêm lịch
        new_schedule = {"day": day, "start": start, "end": end, "players": []}
        data["weeks"][week_key]["schedule"].append(new_schedule)
        save_data()

        # Tạo khảo sát cho nhóm
        keyboard = [[InlineKeyboardButton("Tham gia", callback_data=f"join:{day}:{start}")],
                    [InlineKeyboardButton("Không tham gia", callback_data=f"leave:{day}:{start}")]]
        await query.message.reply_text(f"Khảo sát đánh cầu lông {day} {start}-{end} đã được tạo:", 
                                       reply_markup=InlineKeyboardMarkup(keyboard))

# --- THAM GIA / KHÔNG THAM GIA ---
async def join_leave(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data_query = query.data
    week_key = get_week_key()
    user_id = query.from_user.id

    if week_key not in data["weeks"]:
        await query.message.reply_text("Tuần này chưa có lịch.")
        return

    parts = data_query.split(":")
    action, day, start = parts[0], parts[1], parts[2]
    for item in data["weeks"][week_key]["schedule"]:
        if item["day"] == day and item["start"] == start:
            if action == "join":
                if user_id not in item["players"]:
                    item["players"].append(user_id)
                await query.message.reply_text("Bạn đã đăng ký tham gia.")
            elif action == "leave":
                if user_id in item["players"]:
                    item["players"].remove(user_id)
                await query.message.reply_text("Bạn đã hủy tham gia.")
            save_data()
            break

# --- XEM LỊCH ---
async def ld(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    week_key = get_week_key()
    if week_key not in data["weeks"]:
        await update.message.reply_text("Tuần này chưa có lịch đánh cầu.")
        return

    week_schedule = data["weeks"][week_key]["schedule"]
    msg = ""
    joined = False
    for item in week_schedule:
        if user_id in item.get("players", []):
            joined = True
            msg += f"{item['day']} {item['start']} - {item['end']}\n"

    if joined:
        await update.message.reply_text(f"Lịch tuần này:\n{msg}")
    else:
        # Hiện khảo sát chưa tham gia
        msg = "Khảo sát tuần này:\n"
        for item in week_schedule:
            if user_id not in item.get("players", []):
                msg += f"{item['day']} {item['start']}-{item['end']}\n"
        if msg.strip() == "Khảo sát tuần này:":
            msg = "Tuần này chưa có lịch đánh cầu."
        await update.message.reply_text(msg)

# --- NHẮC THANH TOÁN ---
async def pay(update: Update, context: ContextTypes.DEFAULT_TYPE):
    week_key = get_week_key()
    if week_key not in data["weeks"]:
        await update.message.reply_text("Tuần này chưa có lịch.")
        return

    week_schedule = data["weeks"][week_key]["schedule"]
    msg = "Những người tham gia cần đóng tiền:\n"
    for item in week_schedule:
        for player in item.get("players", []):
            msg += f"- UserID {player}: 100k\n"  # ví dụ 100k/sân
    msg += "\nChuyển tiền vào TK XYZ"
    await update.message.reply_text(msg)

# --- RUN BOT ---
app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("make", make))
app.add_handler(CommandHandler("ld", ld))
app.add_handler(CommandHandler("pay", pay))
app.add_handler(CallbackQueryHandler(join_leave, pattern="^(join|leave):"))
app.add_handler(CallbackQueryHandler(button, pattern="^(day|start|end):"))

app.run_polling()
