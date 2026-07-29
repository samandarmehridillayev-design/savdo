import os
import asyncio
import logging
from aiohttp import web
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardButton, InlineKeyboardMarkup,
    KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

# ==================== SOZLAMALAR ====================
BOT_TOKEN = "8958413425:AAHkaLSFg0e6aIguVvHjlC5FRuDrLAAx1Y0"  # BotFather'dan olingan token
ADMIN_ID = 8004582786  # Telegram ID raqamingiz
ADMIN_USERNAME = "samandarmexridillayev"  # Telegram username'ingiz (@ siz yozing)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ==================== MAHSULOTLAR BAZASI ====================
PRODUCTS = {
    "bags": [
        {
            "id": "b1",
            "name": "Charm barsetka (Qora)",
            "price": "180 000 so'm",
            "desc": "Klassik uslubdagi charm barsetka.",
            "photo": "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=500"
        },
        {
            "id": "b2",
            "name": "Sport sumkasi (Nike)",
            "price": "220 000 so'm",
            "desc": "Sayohat va sport uchun qulay sumka.",
            "photo": "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=500"
        }
    ],
    "clothes": [],
    "shoes": []
}


# ==================== HOLATLAR (FSM) ====================
class OrderState(StatesGroup):
    waiting_for_phone = State()
    waiting_for_address = State()


class AddProductState(StatesGroup):
    category = State()
    name = State()
    desc = State()
    price = State()
    photo = State()


# ==================== TUGMALAR (KEYBOARDS) ====================
def main_menu(user_id):
    buttons = [
        [InlineKeyboardButton(text="🛍 Katalogni ko'rish", callback_data="catalog")],
        [InlineKeyboardButton(text="📞 Biz bilan aloqa", callback_data="contact")]
    ]
    if user_id == ADMIN_ID:
        buttons.append([InlineKeyboardButton(text="➕ Yangi mahsulot qo'shish", callback_data="admin_add_product")])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def catalog_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👜 Sumka / Barsetka", callback_data="cat_bags_0")],
        [InlineKeyboardButton(text="👕 Kiyim-kechak", callback_data="cat_clothes_0")],
        [InlineKeyboardButton(text="👟 Oyoq kiyimlar", callback_data="cat_shoes_0")],
        [InlineKeyboardButton(text="⬅️ Bosh menyuga qaytish", callback_data="main_menu")]
    ])


def phone_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True
    )


def get_product_keyboard(category, index, total, product_id, user_id):
    nav_buttons = []

    if index > 0:
        nav_buttons.append(InlineKeyboardButton(text="⬅️ Oldingi", callback_data=f"cat_{category}_{index - 1}"))

    nav_buttons.append(InlineKeyboardButton(text=f"{index + 1}/{total}", callback_data="ignore"))

    if index < total - 1:
        nav_buttons.append(InlineKeyboardButton(text="Keyingi ➡️", callback_data=f"cat_{category}_{index + 1}"))

    keyboard = [
        nav_buttons,
        [InlineKeyboardButton(text="🛍 Buyurtma berish", callback_data=f"order_{product_id}")],
        [InlineKeyboardButton(text="👨‍💻 Sotuvchi bilan bog'lanish", url=f"https://t.me/{ADMIN_USERNAME}")]
    ]

    # Faqat admin uchun O'CHIRISH tugmasi
    if user_id == ADMIN_ID:
        keyboard.append([InlineKeyboardButton(text="🗑 Ushbu mahsulotni o'chirish",
                                              callback_data=f"delete_{category}_{product_id}")])

    keyboard.append([InlineKeyboardButton(text="📂 Kataloqqa qaytish", callback_data="catalog")])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# ==================== HANDLERLAR ====================

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    await message.answer(
        f"Assalomu alaykum, {message.from_user.first_name}!\n"
        f"Onlayn do'konimizga xush kelibsiz. Kerakli bo'limni tanlang:",
        reply_markup=main_menu(message.from_user.id)
    )


@dp.callback_query(F.data == "main_menu")
async def back_to_main(callback: types.CallbackQuery):
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.message.answer("Bosh menyu:", reply_markup=main_menu(callback.from_user.id))
    await callback.answer()


@dp.callback_query(F.data == "catalog")
async def show_catalog(callback: types.CallbackQuery):
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.message.answer("Kategoriyalardan birini tanlang:", reply_markup=catalog_menu())
    await callback.answer()


@dp.callback_query(F.data == "contact")
async def show_contact(callback: types.CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👨‍💻 Sotuvchi bilan bog'lanish", url=f"https://t.me/{ADMIN_USERNAME}")],
        [InlineKeyboardButton(text="⬅️ Ortga", callback_data="main_menu")]
    ])
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.message.answer(
        "📞 <b>Savollaringiz bormi?</b>\n\nSotuvchimiz bilan to'g'ridan-to'g'ri bog'lanishingiz mumkin.",
        parse_mode="HTML",
        reply_markup=kb
    )
    await callback.answer()


# ==================== PAGINATSIYA VA MAHSULOTLARNI KO'RSATISH ====================
@dp.callback_query(F.data.startswith("cat_"))
async def show_paginated_products(callback: types.CallbackQuery):
    parts = callback.data.split("_")
    category = parts[1]
    index = int(parts[2])

    products = PRODUCTS.get(category, [])

    if not products:
        await callback.answer("Ushbu bo'limda hozircha mahsulot yo'q!", show_alert=True)
        return

    item = products[index]
    total = len(products)

    caption = (
        f"<b>{item['name']}</b>\n\n"
        f"📝 {item['desc']}\n"
        f"💰 <b>Narxi:</b> {item['price']}"
    )

    kb = get_product_keyboard(category, index, total, item['id'], callback.from_user.id)

    try:
        await callback.message.delete()
    except Exception:
        pass

    await callback.message.answer_photo(
        photo=item["photo"],
        caption=caption,
        parse_mode="HTML",
        reply_markup=kb
    )
    await callback.answer()


@dp.callback_query(F.data == "ignore")
async def ignore_click(callback: types.CallbackQuery):
    await callback.answer()


# ==================== BUYURTMA BERISH ====================
@dp.callback_query(F.data.startswith("order_"))
async def start_order(callback: types.CallbackQuery, state: FSMContext):
    product_id = callback.data.split("_")[1]

    selected_product = None
    for cat in PRODUCTS.values():
        for p in cat:
            if p["id"] == product_id:
                selected_product = p
                break

    await state.update_data(product_name=selected_product["name"], product_price=selected_product["price"])
    await state.set_state(OrderState.waiting_for_phone)

    await callback.message.answer(
        "Buyurtmani rasmiylashtirish uchun pastdagi tugma orqali **telefon raqamingizni yuboring**:",
        reply_markup=phone_keyboard(),
        parse_mode="Markdown"
    )
    await callback.answer()


@dp.message(OrderState.waiting_for_phone, F.contact | F.text)
async def process_phone(message: types.Message, state: FSMContext):
    phone = message.contact.phone_number if message.contact else message.text
    await state.update_data(phone=phone)
    await state.set_state(OrderState.waiting_for_address)
    await message.answer("Rahmat! Endi yetkazib berish **manzilini** kiriting:", reply_markup=ReplyKeyboardRemove())


@dp.message(OrderState.waiting_for_address)
async def process_address(message: types.Message, state: FSMContext):
    address = message.text
    user_data = await state.get_data()

    await message.answer("✅ **Buyurtmangiz qabul qilindi!** Tez orada siz bilan bog'lanamiz.",
                         reply_markup=main_menu(message.from_user.id), parse_mode="Markdown")

    admin_text = (
        f"📥 <b>YANGI BUYURTMA!</b>\n\n"
        f"🛍 <b>Mahsulot:</b> {user_data['product_name']}\n"
        f"💰 <b>Narxi:</b> {user_data['product_price']}\n\n"
        f"👤 <b>Xaridor:</b> {message.from_user.full_name} (@{message.from_user.username})\n"
        f"📱 <b>Tel:</b> {user_data['phone']}\n"
        f"📍 <b>Manzil:</b> {address}"
    )
    try:
        await bot.send_message(chat_id=ADMIN_ID, text=admin_text, parse_mode="HTML")
    except Exception as e:
        logging.error(f"Adminga xabar yuborishda xatolik: {e}")

    await state.clear()


# ==================== ADMIN: MAHSULOT QO'SHISH ====================
@dp.callback_query(F.data == "admin_add_product")
async def start_add_product(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Siz admin emassiz!", show_alert=True)
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👜 Sumka / Barsetka", callback_data="addcat_bags")],
        [InlineKeyboardButton(text="👕 Kiyim-kechak", callback_data="addcat_clothes")],
        [InlineKeyboardButton(text="👟 Oyoq kiyimlar", callback_data="addcat_shoes")]
    ])
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.message.answer("Qaysi kategoriyaga mahsulot qo'shmoqchisiz?", reply_markup=kb)
    await state.set_state(AddProductState.category)
    await callback.answer()


@dp.callback_query(AddProductState.category, F.data.startswith("addcat_"))
async def process_add_category(callback: types.CallbackQuery, state: FSMContext):
    category = callback.data.split("_")[1]
    await state.update_data(category=category)
    await state.set_state(AddProductState.name)
    await callback.message.answer("Mahsulot nomini kiriting:")
    await callback.answer()


@dp.message(AddProductState.name)
async def process_add_name(message: types.Message, state: FSMContext):
    await state.update_data(name=message.text)
    await state.set_state(AddProductState.desc)
    await message.answer("Mahsulot haqida qisqacha tavsif yozing:")


@dp.message(AddProductState.desc)
async def process_add_desc(message: types.Message, state: FSMContext):
    await state.update_data(desc=message.text)
    await state.set_state(AddProductState.price)
    await message.answer("Mahsulot narxini kiriting (masalan: <i>200 000 so'm</i>):", parse_mode="HTML")


@dp.message(AddProductState.price)
async def process_add_price(message: types.Message, state: FSMContext):
    await state.update_data(price=message.text)
    await state.set_state(AddProductState.photo)
    await message.answer("Endi ushbu mahsulotning **rasmini** yuboring:", parse_mode="Markdown")


@dp.message(AddProductState.photo, F.photo)
async def process_add_photo(message: types.Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    data = await state.get_data()

    category = data["category"]
    new_id = f"{category[0]}_{len(PRODUCTS[category]) + 1}"

    new_product = {
        "id": new_id,
        "name": data["name"],
        "price": data["price"],
        "desc": data["desc"],
        "photo": photo_id
    }

    PRODUCTS[category].append(new_product)

    await message.answer("✅ **Mahsulot katalogga muvaffaqiyatli qo'shildi!**",
                         reply_markup=main_menu(message.from_user.id), parse_mode="Markdown")
    await state.clear()


# ==================== ADMIN: MAHSULOTNI O'CHIRISH ====================
@dp.callback_query(F.data.startswith("delete_"))
async def delete_product_handler(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Siz admin emassiz!", show_alert=True)
        return

    parts = callback.data.split("_")
    category = parts[1]
    product_id = parts[2]

    global PRODUCTS
    PRODUCTS[category] = [p for p in PRODUCTS[category] if p["id"] != product_id]

    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.message.answer("🗑 **Mahsulot katalogdan o'chirildi!**",
                                  reply_markup=main_menu(callback.from_user.id), parse_mode="Markdown")
    await callback.answer()


# ==================== RENDER UCHUN DUMMY SERVER ====================
async def handle_health_check(request):
    return web.Response(text="Bot runs smoothly!")

async def start_health_server():
    app = web.Application()
    app.router.add_get("/", handle_health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


# ==================== MAIN FUNK SIYA ====================
async def main():
    logging.basicConfig(level=logging.INFO)
    
    # 1. Portni ochib turuvchi soxta HTTP serverni ishga tushirish
    await start_health_server()
    
    # 2. Telegram bot pollingini ishga tushirish
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
