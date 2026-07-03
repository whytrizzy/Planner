import os
import asyncio
import logging
from aiogram import Bot, Dispatcher, html, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.filters import CommandStart, Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from dotenv import load_dotenv

import database as db
from aiohttp import web

# Load environment variables
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

if not TOKEN or TOKEN == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
    logging.warning("DIQQAT: .env faylida BOT_TOKEN o'rnatilmagan!")

bot = Bot(token=TOKEN) if TOKEN else None
dp = Dispatcher()

# States
class AddPlan(StatesGroup):
    waiting_for_title = State()
    waiting_for_datetime = State()

class EditPlan(StatesGroup):
    waiting_for_title = State()
    waiting_for_datetime = State()

# Keyboards
def main_menu_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📅 Mening rejalarim")],
            [KeyboardButton(text="➕ Yangi reja qo'shish")],
            [KeyboardButton(text="ℹ️ Yordam")]
        ],
        resize_keyboard=True
    )

def cancel_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="❌ Bekor qilish")]
        ],
        resize_keyboard=True
    )

# Helper function to check if input is a command or menu option, and redirect if so
async def check_cancel_or_redirect(message: Message, state: FSMContext) -> bool:
    text = message.text
    if not text:
        return False
        
    if text == "❌ Bekor qilish":
        await state.clear()
        await message.answer("Amal bekor qilindi.", reply_markup=main_menu_keyboard())
        return True
    
    menu_options = ["📅 Mening rejalarim", "➕ Yangi reja qo'shish", "ℹ️ Yordam"]
    if text in menu_options or text.startswith("/"):
        await state.clear()
        if text == "📅 Mening rejalarim":
            await show_plans_list(message, message.from_user.id)
        elif text == "➕ Yangi reja qo'shish":
            await cmd_add_plan(message, state)
        elif text == "ℹ️ Yordam" or text.startswith("/help"):
            await cmd_help(message)
        elif text.startswith("/start"):
            await cmd_start(message)
        return True
    return False

# Handlers
@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        f"Salom, {html.bold(message.from_user.full_name)}! "
        f"Men kunlik rejalaringizni tartibga solishda yordam beradigan botman.\n\n"
        f"Quyidagi tugmalardan foydalanib o'z rejalaringizni boshqarishingiz mumkin.",
        reply_markup=main_menu_keyboard()
    )

@dp.message(F.text == "ℹ️ Yordam")
@dp.message(Command("help"))
async def cmd_help(message: Message):
    help_text = (
        "🤖 **Botdan foydalanish bo'yicha yo'riqnoma:**\n\n"
        "➕ **Yangi reja qo'shish**: Ushbu tugma orqali yangi reja kiritishingiz mumkin. "
        "Bot dastlab reja nomini, so'ngra uning sanasi va vaqtini so'raydi.\n\n"
        "📅 **Mening rejalarim**: Barcha faol rejalaringizni ko'rishingiz mumkin. "
        "Har bir reja raqami ustiga bosib, uni o'chirishingiz yoki ma'lumotlarini (nomi, vaqti) o'zgartirishingiz mumkin.\n\n"
        "❌ **Bekor qilish**: Istalgan bosqichda amalni bekor qilib, bosh menyuga qaytish imkonini beradi."
    )
    await message.answer(help_text, parse_mode="Markdown")

async def show_plans_list(message: Message, user_id: int, edit_msg: bool = False):
    plans = db.get_user_plans(user_id)
    if not plans:
        text = "Sizda hozircha hech qanday reja yo'q. Yangi reja qo'shish uchun pastdagi tugmani bosing."
        if edit_msg:
            await message.edit_text(text)
        else:
            await message.answer(text, reply_markup=main_menu_keyboard())
        return

    text = "📅 **Sizning rejalaringiz:**\n\n"
    keyboard_buttons = []
    row = []
    for index, plan in enumerate(plans, 1):
        text += f"{index}️⃣ **{plan['title']}**\n📅 Vaqti: {plan['plan_datetime']}\n\n"
        row.append(InlineKeyboardButton(text=str(index), callback_data=f"view_plan:{plan['id']}"))
        if len(row) == 5:
            keyboard_buttons.append(row)
            row = []
    if row:
        keyboard_buttons.append(row)

    markup = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    if edit_msg:
        await message.edit_text(text, reply_markup=markup, parse_mode="Markdown")
    else:
        await message.answer(text, reply_markup=markup, parse_mode="Markdown")

@dp.message(F.text == "📅 Mening rejalarim")
async def cmd_my_plans(message: Message):
    await show_plans_list(message, message.from_user.id)

# FSM Add Plan Flow
@dp.message(F.text == "➕ Yangi reja qo'shish")
async def cmd_add_plan(message: Message, state: FSMContext):
    await state.set_state(AddPlan.waiting_for_title)
    await message.answer(
        "📝 Yangi rejaning nomini kiriting:",
        reply_markup=cancel_keyboard()
    )

@dp.message(AddPlan.waiting_for_title)
async def process_add_title(message: Message, state: FSMContext):
    if await check_cancel_or_redirect(message, state):
        return
        
    await state.update_data(title=message.text)
    await state.set_state(AddPlan.waiting_for_datetime)
    await message.answer(
        "📅 Rejaning sanasi va vaqtini kiriting.\n"
        "Masalan: `2026-07-04 15:00` yoki `Bugun 18:30` yoki shunchaki `Ertaga`",
        reply_markup=cancel_keyboard(),
        parse_mode="Markdown"
    )

@dp.message(AddPlan.waiting_for_datetime)
async def process_add_datetime(message: Message, state: FSMContext):
    if await check_cancel_or_redirect(message, state):
        return

    user_data = await state.get_data()
    title = user_data['title']
    plan_datetime = message.text

    db.add_plan(message.from_user.id, title, plan_datetime)
    await state.clear()

    await message.answer(
        f"✅ Yangi reja muvaffaqiyatli qo'shildi!\n\n"
        f"📝 **Nomi:** {title}\n"
        f"📅 **Vaqti:** {plan_datetime}",
        reply_markup=main_menu_keyboard(),
        parse_mode="Markdown"
    )

# Inline Callbacks
@dp.callback_query(F.data.startswith("view_plan:"))
async def process_view_plan(callback: CallbackQuery):
    plan_id = int(callback.data.split(":")[1])
    plan = db.get_plan_by_id(plan_id)
    if not plan:
        await callback.answer("Reja topilmadi yoki allaqachon o'chirilgan.", show_alert=True)
        await show_plans_list(callback.message, callback.from_user.id, edit_msg=True)
        return

    text = (
        f"📋 **Reja tafsilotlari:**\n\n"
        f"📝 **Nomi:** {plan['title']}\n"
        f"📅 **Vaqti:** {plan['plan_datetime']}\n\n"
        f"Quyidagi amallardan birini tanlang:"
    )

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✍️ Nomni o'zgartirish", callback_data=f"edit_title:{plan_id}"),
            InlineKeyboardButton(text="📅 Vaqtni o'zgartirish", callback_data=f"edit_time:{plan_id}")
        ],
        [
            InlineKeyboardButton(text="❌ O'chirish", callback_data=f"delete_plan:{plan_id}")
        ],
        [
            InlineKeyboardButton(text="⬅️ Ro'yxatga qaytish", callback_data="back_to_list")
        ]
    ])

    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode="Markdown")
    await callback.answer()

@dp.callback_query(F.data == "back_to_list")
async def process_back_to_list(callback: CallbackQuery):
    await show_plans_list(callback.message, callback.from_user.id, edit_msg=True)
    await callback.answer()

@dp.callback_query(F.data.startswith("delete_plan:"))
async def process_delete_plan(callback: CallbackQuery):
    plan_id = int(callback.data.split(":")[1])
    db.delete_plan(plan_id)
    await callback.answer("Reja o'chirildi!", show_alert=True)
    await show_plans_list(callback.message, callback.from_user.id, edit_msg=True)

# FSM Edit Plan Flow
@dp.callback_query(F.data.startswith("edit_title:"))
async def edit_title_callback(callback: CallbackQuery, state: FSMContext):
    plan_id = int(callback.data.split(":")[1])
    await state.set_state(EditPlan.waiting_for_title)
    await state.update_data(edit_plan_id=plan_id)
    await callback.message.answer(
        "📝 Rejaning yangi nomini kiriting:",
        reply_markup=cancel_keyboard()
    )
    await callback.answer()

@dp.message(EditPlan.waiting_for_title)
async def process_edit_title(message: Message, state: FSMContext):
    if await check_cancel_or_redirect(message, state):
        return

    data = await state.get_data()
    plan_id = data.get("edit_plan_id")
    new_title = message.text

    db.update_plan_title(plan_id, new_title)
    await state.clear()
    
    await message.answer(
        f"✅ Reja nomi muvaffaqiyatli o'zgartirildi: **{new_title}**",
        reply_markup=main_menu_keyboard(),
        parse_mode="Markdown"
    )
    await show_plans_list(message, message.from_user.id)

@dp.callback_query(F.data.startswith("edit_time:"))
async def edit_time_callback(callback: CallbackQuery, state: FSMContext):
    plan_id = int(callback.data.split(":")[1])
    await state.set_state(EditPlan.waiting_for_datetime)
    await state.update_data(edit_plan_id=plan_id)
    await callback.message.answer(
        "📅 Yangi sana va vaqtni kiriting (masalan: 2026-07-04 15:00):",
        reply_markup=cancel_keyboard()
    )
    await callback.answer()

@dp.message(EditPlan.waiting_for_datetime)
async def process_edit_datetime(message: Message, state: FSMContext):
    if await check_cancel_or_redirect(message, state):
        return

    data = await state.get_data()
    plan_id = data.get("edit_plan_id")
    new_datetime = message.text

    db.update_plan_datetime(plan_id, new_datetime)
    await state.clear()
    
    await message.answer(
        f"✅ Reja vaqti muvaffaqiyatli o'zgartirildi: **{new_datetime}**",
        reply_markup=main_menu_keyboard(),
        parse_mode="Markdown"
    )
    await show_plans_list(message, message.from_user.id)

# Startup
async def on_startup():
    logging.info("Ma'lumotlar bazasi yuklanmoqda...")
    db.init_db()

# Dummy Web Server for Railway Health Check
async def handle_health_check(request):
    return web.Response(text="Bot is running!")

async def start_dummy_web_server():
    port = int(os.getenv("PORT", 8080))
    app = web.Application()
    app.router.add_get('/', handle_health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()
    logging.info(f"Dummy health check server running on port {port}")

async def main():
    if not TOKEN or TOKEN == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
        logging.error("BOT_TOKEN aniqlanmadi yoki o'zgartirilmadi. Iltimos, .env fayliga haqiqiy Telegram Bot Tokenini yozing!")
        return
        
    dp.startup.register(on_startup)
    
    # Port aniqlanganda (masalan, Railway/Heroku) dummy serverni orqa fonda ishga tushirish
    if os.getenv("PORT"):
        await start_dummy_web_server()
        
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
