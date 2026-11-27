import asyncio
import sqlite3
from aiogram import Bot, Dispatcher, types
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer


LOCAL_SERVER_URL = "telegram-bot-api-production-2a368d0b.up.railway.app"

session = AiohttpSession(
    api=TelegramAPIServer.from_base(LOCAL_SERVER_URL)
)
from aiogram.filters import CommandStart, Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramBadRequest

# ===== 1. SOZLAMALAR =====
BOT_TOKEN = "9272380347:AAFNLOH-wF68SG9IheV2pDVKedNmviKaNcg" 
ADMIN_ID = 9169887474
CHANNEL_USERNAME = "@ult1matemovies"  
CHANNEL_LINK = "https://t.me/ult1matemovies" 

bot = Bot(token=BOT_TOKEN, session=session)
dp = Dispatcher()

# ===== 2. MA'LUMOTLAR BAZASI =====
conn = sqlite3.connect('movies.db')
cursor = conn.cursor()
# Kinolar jadvali
cursor.execute('''CREATE TABLE IF NOT EXISTS movies 
                  (code TEXT PRIMARY KEY, file_id TEXT)''')
# Foydalanuvchilarning saqlangan kinolari jadvali
cursor.execute('''CREATE TABLE IF NOT EXISTS favorites 
                  (user_id INTEGER, code TEXT)''')
conn.commit()

# Majburiy a'zolikni tekshirish
async def check_subscription(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user_id)
        if member.status in [ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR]:
            return True
        return False
    except Exception:
        return False

# ===== 3. START BUYRUG'I =====
@dp.message(CommandStart())
async def start_cmd(message: types.Message):
    is_subbed = await check_subscription(message.from_user.id)
    
    if not is_subbed:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 Kanalga a'zo bo'lish", url=CHANNEL_LINK)],
            [InlineKeyboardButton(text="✅ A'zo bo'ldim, tekshirish", callback_data="check_sub")]
        ])
        await message.answer("Botdan foydalanish uchun iltimos, avval kanalimizga a'zo bo'ling!", reply_markup=kb)
        return

    # Pastdagi doimiy tugma (Mening kinolarim)
    from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
    reply_kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="⭐️ Mening kinolarim")]],
        resize_keyboard=True
    )
    
    text = (
        "🍿 **Xush kelibsiz!**\n\n"
        "Kino ko'rish uchun shunchaki **kino kodini** yuboring (Masalan: `101`).\n"
        "Kinoni saqlab qo'yish uchun esa kino ostidagi '⭐️ Saqlash' tugmasini bosing."
    )
    await message.answer(text, parse_mode="Markdown", reply_markup=reply_kb)

# Obuna bo'ldim tugmasi
@dp.callback_query(lambda c: c.data == "check_sub")
async def check_sub_callback(callback: types.CallbackQuery):
    is_subbed = await check_subscription(callback.from_user.id)
    if is_subbed:
        await callback.message.delete()
        await callback.message.answer("Rahmat! Endi botdan foydalanishingiz mumkin. Kino kodini yuboring.")
        # Menyuni qayta chiqarish
        await start_cmd(callback.message)
    else:
        await callback.answer("Siz hali kanalga a'zo bo'lmadingiz!", show_alert=True)

# ===== 4. ADMIN KINO YUKLAYDI =====
@dp.message(lambda m: (m.video or m.document or m.text) and m.from_user.id == ADMIN_ID)
async def save_movie(message: types.Message):
    code = None
    if message.text and message.text.startswith('/add'):
        parts = message.text.split()
        if len(parts) > 1: code = parts[1]
    elif message.caption and message.caption.startswith('/add'):
        parts = message.caption.split()
        if len(parts) > 1: code = parts[1]

    if code:
        if message.text:
            await message.answer(f"✅ Kod qabul qilindi: {code}.\nEndi shu kod ostiga kinoni (video) yuboring.")
            return
        if message.video or message.document:
            file_id = message.video.file_id if message.video else message.document.file_id
            cursor.execute("INSERT OR REPLACE INTO movies VALUES (?,?)", (code, file_id))
            conn.commit()
            await message.answer(f"✅ Kino muvaffaqiyatli saqlandi! Kod: {code}")
            return

    if message.video or message.document:
        await message.answer("Kino saqlash uchun video ostidagi izohga /add KOD deb yozing.")

# ===== 5. FOYDALANUVCHI KOD KIRITADI (Kino qidirish) =====
@dp.message(lambda m: m.text == "⭐️ Mening kinolarim")
async def show_favorites(message: types.Message):
    # Foydalanuvchining saqlangan kinolarini bazadan qidiramiz
    cursor.execute("SELECT code FROM favorites WHERE user_id=?", (message.from_user.id,))
    fav_codes = cursor.fetchall()
    
    if not fav_codes:
        await message.answer("Sizda hali saqlangan kinolar yo'q. Kino ko'rib, ostidagi '⭐️ Saqlash' tugmasini bosing.")
        return
    
    await message.answer("⭐️ **Sizning saqlangan kinolaringiz:**\nKinolarni ko'rish uchun kodni bosing yoki o'zingiz yozing.")
    
    # Har bir saqlangan kino uchun tugma yasaymiz
    buttons = []
    for row in fav_codes:
        c = row[0]
        buttons.append([InlineKeyboardButton(text=f"🎬 Kino kodi: {c}", callback_data=f"getfav_{c}")])
    
    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await message.answer("Quyidagi ro'yxatdan tanlang:", reply_markup=kb)

@dp.message()
async def get_movie(message: types.Message):
    if message.text and message.text.startswith('/'):
        return
    if not message.text:
        return
    
    is_subbed = await check_subscription(message.from_user.id)
    if not is_subbed:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 Kanalga qayta a'zo bo'lish", url=CHANNEL_LINK)]
        ])
        await message.answer("Siz kanaldan chiqib ketgansiz. Iltimos qayta a'zo bo'ling.", reply_markup=kb)
        return
        
    code = message.text.strip()
    cursor.execute("SELECT file_id FROM movies WHERE code=?", (code,))
    result = cursor.fetchone()
    
    if result:
        file_id = result[0]
        # Kino ostiga "Saqlash" tugmasini qo'shamiz
        save_kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⭐️ Saqlash", callback_data=f"save_{code}")]
        ])
        await message.answer_video(video=file_id, caption=f"🎬 Kino kodi: {code}", reply_markup=save_kb)
    else:
        await message.answer("❌ Bunday kodli kino topilmadi.")

# ===== 6. TUGMALAR BOSILGANDA ISHLAYDIGAN QISM =====
# Kinoni saqlash tugmasi bosilganda
@dp.callback_query(lambda c: c.data.startswith("save_"))
async def save_to_fav(callback: types.CallbackQuery):
    code = callback.data.split("_")[1]
    user_id = callback.from_user.id
    
    # Avval saqlaganmi tekshiramiz
    cursor.execute("SELECT * FROM favorites WHERE user_id=? AND code=?", (user_id, code))
    if cursor.fetchone():
        await callback.answer("Siz bu kinoni allaqachon saqlagansiz!", show_alert=True)
        return
        
    cursor.execute("INSERT INTO favorites VALUES (?,?)", (user_id, code))
    conn.commit()
    await callback.answer("✅ Kino muvaffaqiyatli saqlandi!", show_alert=True)

# "Mening kinolarim" ro'yxatidan kino tanlanganda
@dp.callback_query(lambda c: c.data.startswith("getfav_"))
async def get_fav_movie(callback: types.CallbackQuery):
    code = callback.data.split("_")[1]
    
    cursor.execute("SELECT file_id FROM movies WHERE code=?", (code,))
    result = cursor.fetchone()
    
    if result:
        save_kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⭐️ Saqlash", callback_data=f"save_{code}")]
        ])
        await callback.message.answer_video(video=result[0], caption=f"🎬 Kino kodi: {code}", reply_markup=save_kb)
        await callback.answer()
    else:
        await callback.answer("Kino topilmadi yoki o'chirilgan.", show_alert=True)

# ===== 7. ISHGA TUSHIRISH =====
async def main():
    print("Bot ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
