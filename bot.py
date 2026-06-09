import asyncio
import sqlite3
from datetime import datetime
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, BotCommand
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# ========== НАСТРОЙКИ ==========
BOT_TOKEN = "8891074023:AAHRzq6WVUd9AX_B0YFnJyAXc-HbVH1Whpo"
ADMIN_ID = 754865631  # ТВОЙ TELEGRAM ID
MAX_ADS_PER_USER = 5  # Максимум активных объявлений от одного пользователя

# ========== СПИСКИ ==========
BRANDS = [
    "BMW", "Mercedes", "Audi", "Volkswagen", "Toyota", 
    "Nissan", "Hyundai", "Kia", "Ford", "Honda",
    "Lexus", "Volvo", "Porsche", "Land Rover", "Mazda",
    "Mitsubishi", "Subaru", "Skoda", "Renault", "Chevrolet"
]

CURRENT_YEAR = datetime.now().year
YEARS = [str(i) for i in range(CURRENT_YEAR, 1969, -1)]

MODELS_BY_BRAND = {
    "BMW": ["E36", "E46", "E39", "E60", "E90", "F30", "G20", "X5 E53", "X5 F15"],
    "Mercedes": ["W124", "W201", "W202", "W210", "W211", "W204", "W212", "G-Class"],
    "Audi": ["A4 B5", "A4 B6", "A6 C5", "A6 C6", "Q5", "Q7", "TT"],
    "Volkswagen": ["Golf 3", "Golf 4", "Golf 5", "Passat B5", "Passat B6", "Tiguan"],
    "Toyota": ["Corolla E110", "Corolla E120", "Camry XV30", "Camry XV40", "Land Cruiser 100", "Land Cruiser 200"]
}

CITIES = ["Москва", "СПб", "Новосибирск", "Екатеринбург", "Казань", "Нижний Новгород", "Челябинск", "Самара"]

# ========== БАЗА ДАННЫХ ==========
conn = sqlite3.connect("autoparts.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS ads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    brand TEXT,
    model TEXT,
    year TEXT,
    part TEXT,
    price INTEGER,
    city TEXT,
    description TEXT,
    photo_id TEXT,
    photo2_id TEXT,
    photo3_id TEXT,
    has_photo INTEGER DEFAULT 0,
    status TEXT DEFAULT 'active',
    premium_until TEXT,
    views INTEGER DEFAULT 0,
    created_at TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS subs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    brand TEXT,
    model TEXT,
    part TEXT,
    city TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS ratings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    seller_id INTEGER,
    buyer_id INTEGER,
    ad_id INTEGER,
    rating INTEGER,
    review TEXT,
    created_at TEXT
)
""")
conn.commit()

# ========== СОСТОЯНИЯ ==========
class SellState(StatesGroup):
    brand = State()
    model = State()
    year = State()
    part = State()
    price = State()
    city = State()
    description = State()
    has_photo = State()
    photo = State()
    photo2 = State()
    photo3 = State()

class SearchState(StatesGroup):
    brand = State()
    model = State()
    part = State()
    city = State()
    price_min = State()
    price_max = State()
    sort_by = State()

class EditState(StatesGroup):
    ad_id = State()
    field = State()
    new_value = State()

# ========== КЛАВИАТУРЫ ==========
def main_menu():
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📦 Продать запчасть", callback_data="sell")],
        [InlineKeyboardButton(text="🔍 Найти запчасть", callback_data="search")],
        [InlineKeyboardButton(text="📋 Мои объявления", callback_data="my_ads")],
        [InlineKeyboardButton(text="🔔 Мои подписки", callback_data="my_subs")],
        [InlineKeyboardButton(text="⭐ Мой рейтинг", callback_data="my_rating")],
        [InlineKeyboardButton(text="📩 Связаться с админом", callback_data="contact_admin")]
    ])
    return keyboard

def brands_keyboard(prefix="brand"):
    buttons = []
    row = []
    for i, brand in enumerate(BRANDS):
        row.append(InlineKeyboardButton(text=brand, callback_data=f"{prefix}_{brand}"))
        if (i + 1) % 4 == 0:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="📝 Другая марка (ввести вручную)", callback_data=f"{prefix}_other")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def models_keyboard(brand, prefix="model"):
    models = MODELS_BY_BRAND.get(brand, [])
    if not models:
        return None
    buttons = []
    row = []
    for i, model in enumerate(models):
        row.append(InlineKeyboardButton(text=model, callback_data=f"{prefix}_{model}"))
        if (i + 1) % 3 == 0:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="📝 Другая модель (ввести вручную)", callback_data=f"{prefix}_other")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def years_keyboard(prefix="year"):
    buttons = []
    row = []
    recent_years = YEARS[:20]
    for i, year in enumerate(recent_years):
        row.append(InlineKeyboardButton(text=year, callback_data=f"{prefix}_{year}"))
        if (i + 1) % 5 == 0:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="📝 Другой год (ввести вручную)", callback_data=f"{prefix}_other")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def cities_keyboard(prefix="city"):
    buttons = []
    row = []
    for i, city in enumerate(CITIES):
        row.append(InlineKeyboardButton(text=city, callback_data=f"{prefix}_{city}"))
        if (i + 1) % 3 == 0:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="📝 Другой город (ввести вручную)", callback_data=f"{prefix}_other")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def photo_choice_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📸 Добавить фото", callback_data="has_photo_yes")],
        [InlineKeyboardButton(text="⏭️ Пропустить (без фото)", callback_data="has_photo_no")]
    ])

def sort_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 По цене (дешевле → дороже)", callback_data="sort_price_asc")],
        [InlineKeyboardButton(text="💰 По цене (дороже → дешевле)", callback_data="sort_price_desc")],
        [InlineKeyboardButton(text="📅 По дате (новые → старые)", callback_data="sort_date_desc")],
        [InlineKeyboardButton(text="🔥 По просмотрам", callback_data="sort_views")],
        [InlineKeyboardButton(text="💎 Премиум в топе", callback_data="sort_premium")]
    ])

def ad_actions_keyboard(ad_id, is_premium=False):
    buttons = []
    if not is_premium:
        buttons.append([InlineKeyboardButton(text="💎 Поднять в топ", callback_data=f"premium_{ad_id}")])
    buttons.append([InlineKeyboardButton(text="✏️ Редактировать", callback_data=f"edit_{ad_id}")])
    buttons.append([InlineKeyboardButton(text="📤 Поделиться", callback_data=f"share_{ad_id}")])
    buttons.append([InlineKeyboardButton(text="❌ Удалить", callback_data=f"delete_{ad_id}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def rating_keyboard(seller_id, ad_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⭐ 1", callback_data=f"rate_{seller_id}_{ad_id}_1"),
         InlineKeyboardButton(text="⭐⭐ 2", callback_data=f"rate_{seller_id}_{ad_id}_2"),
         InlineKeyboardButton(text="⭐⭐⭐ 3", callback_data=f"rate_{seller_id}_{ad_id}_3"),
         InlineKeyboardButton(text="⭐⭐⭐⭐ 4", callback_data=f"rate_{seller_id}_{ad_id}_4"),
         InlineKeyboardButton(text="⭐⭐⭐⭐⭐ 5", callback_data=f"rate_{seller_id}_{ad_id}_5")]
    ])

# ========== СОЗДАЕМ БОТА ==========
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# ========== НАСТРОЙКА МЕНЮ КОМАНД ==========
async def set_commands():
    commands = [
        BotCommand(command="start", description="🚗 Главное меню"),
        BotCommand(command="sell", description="📦 Продать запчасть"),
        BotCommand(command="search", description="🔍 Найти запчасть"),
        BotCommand(command="my_ads", description="📋 Мои объявления"),
        BotCommand(command="my_subs", description="🔔 Мои подписки"),
        BotCommand(command="my_rating", description="⭐ Мой рейтинг"),
        BotCommand(command="myid", description="🆔 Мой Telegram ID"),
    ]
    await bot.set_my_commands(commands)

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========
def get_seller_rating(seller_id):
    cursor.execute("SELECT AVG(rating), COUNT(*) FROM ratings WHERE seller_id=?", (seller_id,))
    result = cursor.fetchone()
    if result[1] == 0:
        return "Нет оценок", 0
    return f"{result[0]:.1f}/5 ({result[1]} оценок)", result[1]

def check_user_ads_limit(user_id):
    cursor.execute("SELECT COUNT(*) FROM ads WHERE user_id=? AND status='active'", (user_id,))
    count = cursor.fetchone()[0]
    return count < MAX_ADS_PER_USER, count

def is_duplicate_ad(user_id, brand, model, part, price):
    cursor.execute("""
        SELECT COUNT(*) FROM ads 
        WHERE user_id=? AND brand=? AND model=? AND part=? AND price=? AND status='active'
    """, (user_id, brand, model, part, price))
    count = cursor.fetchone()[0]
    return count > 0

# ========== КОМАНДЫ ==========
@dp.message(Command("start"))
async def start(message: Message):
    await message.answer(
        "🚗 *Автозапчасти Бот*\n\n"
        "Продавай и находи любые запчасти для авто!\n"
        "Используй кнопки ниже 👇\n\n"
        "✨ *Функции:*\n"
        "• 📸 Можно добавлять без фото\n"
        "• 📅 Выбор года из списка\n"
        "• 💎 Поднятие объявления в топ\n"
        "• 📍 Фильтр по городу\n"
        "• 💰 Фильтр по цене\n"
        "• 🔒 Защита от спама\n"
        "• 💬 Анонимное общение",
        reply_markup=main_menu(),
        parse_mode="Markdown"
    )

@dp.message(Command("myid"))
async def show_id(message: Message):
    await message.answer(f"🆔 *Ваш Telegram ID:* `{message.from_user.id}`", parse_mode="Markdown")

@dp.message(Command("sell"))
async def cmd_sell(message: Message, state: FSMContext):
    can_sell, ads_count = check_user_ads_limit(message.from_user.id)
    if not can_sell:
        await message.answer(
            f"❌ *Вы достигли лимита объявлений!*\n\n"
            f"У вас уже есть {ads_count} активных объявлений.\n"
            f"Максимум: {MAX_ADS_PER_USER} объявлений.\n\n"
            f"Чтобы добавить новое, удалите одно из старых в разделе «Мои объявления».",
            parse_mode="Markdown"
        )
        return
    await message.answer(
        "Выберите *марку авто* из списка 👇",
        reply_markup=brands_keyboard(),
        parse_mode="Markdown"
    )
    await state.set_state(SellState.brand)

@dp.message(Command("search"))
async def cmd_search(message: Message, state: FSMContext):
    await message.answer(
        "Выберите *марку авто* для поиска:",
        reply_markup=brands_keyboard("search_brand"),
        parse_mode="Markdown"
    )
    await state.set_state(SearchState.brand)

@dp.message(Command("my_ads"))
async def cmd_my_ads(message: Message):
    cursor.execute("SELECT id, brand, model, part, price, premium_until, has_photo FROM ads WHERE user_id=? AND status='active'", (message.from_user.id,))
    ads = cursor.fetchall()
    
    if not ads:
        await message.answer("📭 У вас нет активных объявлений.")
    else:
        for ad in ads:
            is_premium = ad[5] and datetime.fromisoformat(ad[5]) > datetime.now() if ad[5] else False
            premium_mark = "💎 " if is_premium else ""
            no_photo_mark = " (без фото)" if ad[6] == 0 else ""
            await message.answer(
                f"{premium_mark}ID: {ad[0]} | {ad[1]} {ad[2]} | {ad[3]} | {ad[4]} ₽{no_photo_mark}",
                reply_markup=ad_actions_keyboard(ad[0], is_premium)
            )

@dp.message(Command("my_subs"))
async def cmd_my_subs(message: Message):
    cursor.execute("SELECT brand, model, part, city FROM subs WHERE user_id=?", (message.from_user.id,))
    subs = cursor.fetchall()
    
    if not subs:
        await message.answer("🔔 У вас нет подписок.")
    else:
        text = "🔔 *Ваши подписки:*\n\n"
        for sub in subs:
            text += f"{sub[0]} {sub[1]} — {sub[2]}"
            if sub[3]:
                text += f" (г. {sub[3]})"
            text += "\n"
        await message.answer(text, parse_mode="Markdown")

@dp.message(Command("my_rating"))
async def cmd_my_rating(message: Message):
    rating, count = get_seller_rating(message.from_user.id)
    await message.answer(
        f"⭐ *Ваш рейтинг:* {rating}",
        parse_mode="Markdown"
    )

# ========== ПРОДАЖА ==========
@dp.callback_query(F.data == "sell")
async def sell_start(callback: CallbackQuery, state: FSMContext):
    can_sell, ads_count = check_user_ads_limit(callback.from_user.id)
    if not can_sell:
        await callback.message.answer(
            f"❌ *Вы достигли лимита объявлений!*\n\n"
            f"У вас уже есть {ads_count} активных объявлений.\n"
            f"Максимум: {MAX_ADS_PER_USER} объявлений.\n\n"
            f"Чтобы добавить новое, удалите одно из старых в разделе «Мои объявления».",
            parse_mode="Markdown"
        )
        await callback.answer()
        return
    
    await callback.message.answer(
        "Выберите *марку авто* из списка 👇\n"
        "Или нажмите «Другая марка» чтобы ввести вручную:",
        reply_markup=brands_keyboard(),
        parse_mode="Markdown"
    )
    await state.set_state(SellState.brand)
    await callback.answer()

@dp.callback_query(SellState.brand, F.data.startswith("brand_"))
async def sell_brand_selected(callback: CallbackQuery, state: FSMContext):
    brand = callback.data.split("_")[1]
    if brand == "other":
        await callback.message.answer("Введите *марку авто* вручную:")
        return
    await state.update_data(brand=brand)
    
    models_kb = models_keyboard(brand)
    if models_kb:
        await callback.message.answer(
            f"✅ Выбрана марка: *{brand}*\n\nВыберите *модель* из списка:",
            reply_markup=models_kb,
            parse_mode="Markdown"
        )
        await state.set_state(SellState.model)
    else:
        await callback.message.answer("Введите *модель*:")
        await state.set_state(SellState.model)
    await callback.answer()

@dp.message(SellState.brand)
async def sell_brand_manual(message: Message, state: FSMContext):
    await state.update_data(brand=message.text)
    await message.answer("Введите *модель*:")
    await state.set_state(SellState.model)

@dp.callback_query(SellState.model, F.data.startswith("model_"))
async def sell_model_selected(callback: CallbackQuery, state: FSMContext):
    model = callback.data.split("_")[1]
    if model == "other":
        await callback.message.answer("Введите *модель* вручную:")
        return
    await state.update_data(model=model)
    await callback.message.answer(
        "Выберите *год выпуска* из списка:",
        reply_markup=years_keyboard(),
        parse_mode="Markdown"
    )
    await state.set_state(SellState.year)
    await callback.answer()

@dp.message(SellState.model)
async def sell_model_manual(message: Message, state: FSMContext):
    await state.update_data(model=message.text)
    await message.answer(
        "Выберите *год выпуска* из списка:",
        reply_markup=years_keyboard(),
        parse_mode="Markdown"
    )
    await state.set_state(SellState.year)

@dp.callback_query(SellState.year, F.data.startswith("year_"))
async def sell_year_selected(callback: CallbackQuery, state: FSMContext):
    year = callback.data.split("_")[1]
    if year == "other":
        await callback.message.answer("Введите *год выпуска* вручную (например: 1998):")
        return
    await state.update_data(year=year)
    await callback.message.answer("Введите *название запчасти*:")
    await state.set_state(SellState.part)
    await callback.answer()

@dp.message(SellState.year)
async def sell_year_manual(message: Message, state: FSMContext):
    await state.update_data(year=message.text)
    await message.answer("Введите *название запчасти*:")
    await state.set_state(SellState.part)

@dp.message(SellState.part)
async def sell_part(message: Message, state: FSMContext):
    await state.update_data(part=message.text)
    await message.answer("Введите *цену* в рублях (только число):")
    await state.set_state(SellState.price)

@dp.message(SellState.price)
async def sell_price(message: Message, state: FSMContext):
    try:
        await state.update_data(price=int(message.text))
        await message.answer(
            "Выберите *город* из списка:",
            reply_markup=cities_keyboard(),
            parse_mode="Markdown"
        )
        await state.set_state(SellState.city)
    except:
        await message.answer("❌ Введите число! Цену цифрами:")

@dp.callback_query(SellState.city, F.data.startswith("city_"))
async def sell_city_selected(callback: CallbackQuery, state: FSMContext):
    city = callback.data.split("_")[1]
    if city == "other":
        await callback.message.answer("Введите *город* вручную:")
        return
    await state.update_data(city=city)
    await callback.message.answer("Введите *описание* (состояние, пробег и т.д.):")
    await state.set_state(SellState.description)
    await callback.answer()

@dp.message(SellState.city)
async def sell_city_manual(message: Message, state: FSMContext):
    await state.update_data(city=message.text)
    await message.answer("Введите *описание* (состояние, пробег и т.д.):")
    await state.set_state(SellState.description)

@dp.message(SellState.description)
async def sell_desc(message: Message, state: FSMContext):
    await state.update_data(description=message.text)
    await message.answer(
        "📸 *Хотите добавить фото?*\n\n"
        "Фото помогает продать запчасть быстрее!",
        reply_markup=photo_choice_keyboard(),
        parse_mode="Markdown"
    )
    await state.set_state(SellState.has_photo)

@dp.callback_query(SellState.has_photo, F.data.startswith("has_photo_"))
async def sell_photo_choice(callback: CallbackQuery, state: FSMContext):
    choice = callback.data.split("_")[2]
    if choice == "yes":
        await state.update_data(has_photo=1)
        await callback.message.answer("📸 Отправьте *первое фото* запчасти (можно ещё 2 после этого):")
        await state.set_state(SellState.photo)
    else:
        await state.update_data(has_photo=0)
        data = await state.get_data()
        await publish_ad(callback.message, state, data)
    await callback.answer()

@dp.message(SellState.photo, F.photo)
async def sell_photo1(message: Message, state: FSMContext):
    await state.update_data(photo_id=message.photo[-1].file_id)
    await message.answer("📸 Отправьте *второе фото* (или нажмите /skip):")
    await state.set_state(SellState.photo2)

@dp.message(SellState.photo2, F.photo)
async def sell_photo2(message: Message, state: FSMContext):
    await state.update_data(photo2_id=message.photo[-1].file_id)
    await message.answer("📸 Отправьте *третье фото* (или нажмите /skip):")
    await state.set_state(SellState.photo3)

@dp.message(Command("skip"))
async def skip_photo(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state == SellState.photo2:
        await state.update_data(photo2_id=None)
        data = await state.get_data()
        await publish_ad(message, state, data)
    elif current_state == SellState.photo3:
        await state.update_data(photo3_id=None)
        data = await state.get_data()
        await publish_ad(message, state, data)
    else:
        await message.answer("Команда не нужна сейчас")

@dp.message(SellState.photo3, F.photo)
async def sell_photo3(message: Message, state: FSMContext):
    await state.update_data(photo3_id=message.photo[-1].file_id)
    data = await state.get_data()
    await publish_ad(message, state, data)

async def publish_ad(message: Message, state: FSMContext, data: dict):
    # Проверка на дубликат
    if is_duplicate_ad(message.from_user.id, data['brand'], data['model'], data['part'], data['price']):
        await message.answer(
            "⚠️ *Такое объявление уже существует!*\n\n"
            "Вы уже выкладывали эту запчасть с такими же параметрами.\n"
            "Измените цену или описание, либо удалите старое объявление.",
            parse_mode="Markdown"
        )
        await state.clear()
        return
    
    cursor.execute("""
        INSERT INTO ads (user_id, brand, model, year, part, price, city, description, photo_id, photo2_id, photo3_id, has_photo, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (message.from_user.id, data['brand'], data['model'], data['year'], 
          data['part'], data['price'], data['city'], data['description'], 
          data.get('photo_id'), data.get('photo2_id'), data.get('photo3_id'),
          1 if data.get('photo_id') else 0, datetime.now().isoformat()))
    conn.commit()
    
    caption = f"✅ Объявление опубликовано!\n\n🚗 {data['brand']} {data['model']} ({data['year']})\n🔧 {data['part']}\n💰 {data['price']} ₽\n📍 {data['city']}\n📝 {data['description']}"
    
    if data.get('photo_id'):
        media = [types.InputMediaPhoto(media=data['photo_id'], caption=caption)]
        if data.get('photo2_id'):
            media.append(types.InputMediaPhoto(media=data['photo2_id']))
        if data.get('photo3_id'):
            media.append(types.InputMediaPhoto(media=data['photo3_id']))
        await message.answer_media_group(media=media)
    else:
        await message.answer(caption)
    
    await state.clear()
    await message.answer("Что дальше?", reply_markup=main_menu())

# ========== ПОИСК ==========
@dp.callback_query(F.data == "search")
async def search_start(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer(
        "Выберите *марку авто* для поиска:",
        reply_markup=brands_keyboard("search_brand"),
        parse_mode="Markdown"
    )
    await state.set_state(SearchState.brand)
    await callback.answer()

@dp.callback_query(SearchState.brand, F.data.startswith("search_brand_"))
async def search_brand_selected(callback: CallbackQuery, state: FSMContext):
    brand = callback.data.split("_")[2]
    if brand == "other":
        await callback.message.answer("Введите *марку* для поиска:")
        return
    await state.update_data(brand=brand)
    
    models_kb = models_keyboard(brand, "search_model")
    if models_kb:
        await callback.message.answer(
            f"✅ Марка: *{brand}*\n\nВыберите *модель*:",
            reply_markup=models_kb,
            parse_mode="Markdown"
        )
        await state.set_state(SearchState.model)
    else:
        await callback.message.answer("Введите *модель*:")
        await state.set_state(SearchState.model)
    await callback.answer()

@dp.message(SearchState.brand)
async def search_brand_manual(message: Message, state: FSMContext):
    await state.update_data(brand=message.text)
    await message.answer("Введите *модель*:")
    await state.set_state(SearchState.model)

@dp.callback_query(SearchState.model, F.data.startswith("search_model_"))
async def search_model_selected(callback: CallbackQuery, state: FSMContext):
    model = callback.data.split("_")[2]
    if model == "other":
        await callback.message.answer("Введите *модель* вручную:")
        return
    await state.update_data(model=model)
    await callback.message.answer("Введите *название запчасти*:")
    await state.set_state(SearchState.part)
    await callback.answer()

@dp.message(SearchState.model)
async def search_model_manual(message: Message, state: FSMContext):
    await state.update_data(model=message.text)
    await message.answer("Введите *название запчасти*:")
    await state.set_state(SearchState.part)

@dp.message(SearchState.part)
async def search_part(message: Message, state: FSMContext):
    await state.update_data(part=message.text)
    await message.answer(
        "Выберите *город* для поиска (или нажмите /skip):",
        reply_markup=cities_keyboard("search_city"),
        parse_mode="Markdown"
    )
    await state.set_state(SearchState.city)

@dp.callback_query(SearchState.city, F.data.startswith("search_city_"))
async def search_city_selected(callback: CallbackQuery, state: FSMContext):
    city = callback.data.split("_")[2]
    if city == "other":
        await callback.message.answer("Введите *город* вручную (или нажмите /skip):")
        return
    await state.update_data(city=city)
    await callback.message.answer(
        "Введите *минимальную цену* (или /skip):",
        parse_mode="Markdown"
    )
    await state.set_state(SearchState.price_min)
    await callback.answer()

@dp.message(SearchState.city)
async def search_city_manual(message: Message, state: FSMContext):
    if message.text == "/skip":
        await state.update_data(city=None)
    else:
        await state.update_data(city=message.text)
    await message.answer("Введите *минимальную цену* (или /skip):")
    await state.set_state(SearchState.price_min)

@dp.message(SearchState.price_min)
async def search_price_min(message: Message, state: FSMContext):
    if message.text == "/skip":
        await state.update_data(price_min=0)
    else:
        await state.update_data(price_min=int(message.text))
    await message.answer("Введите *максимальную цену* (или /skip):")
    await state.set_state(SearchState.price_max)

@dp.message(SearchState.price_max)
async def search_price_max(message: Message, state: FSMContext):
    if message.text == "/skip":
        await state.update_data(price_max=999999999)
    else:
        await state.update_data(price_max=int(message.text))
    await message.answer(
        "Выберите *сортировку*:",
        reply_markup=sort_keyboard(),
        parse_mode="Markdown"
    )
    await state.set_state(SearchState.sort_by)

@dp.callback_query(SearchState.sort_by)
async def search_sort(callback: CallbackQuery, state: FSMContext):
    sort_by = callback.data.split("_")[1]
    data = await state.get_data()
    
    query = "SELECT id, brand, model, year, part, price, city, description, photo_id, user_id, premium_until, views, has_photo FROM ads WHERE status='active'"
    params = []
    
    if data.get('brand'):
        query += " AND brand LIKE ?"
        params.append(f"%{data['brand']}%")
    if data.get('model'):
        query += " AND model LIKE ?"
        params.append(f"%{data['model']}%")
    if data.get('part'):
        query += " AND part LIKE ?"
        params.append(f"%{data['part']}%")
    if data.get('city'):
        query += " AND city = ?"
        params.append(data['city'])
    if data.get('price_min'):
        query += " AND price >= ?"
        params.append(data['price_min'])
    if data.get('price_max'):
        query += " AND price <= ?"
        params.append(data['price_max'])
    
    if sort_by == "price_asc":
        query += " ORDER BY price ASC"
    elif sort_by == "price_desc":
        query += " ORDER BY price DESC"
    elif sort_by == "views":
        query += " ORDER BY views DESC"
    elif sort_by == "premium":
        query += " ORDER BY CASE WHEN premium_until > datetime('now') THEN 1 ELSE 0 END DESC, created_at DESC"
    else:
        query += " ORDER BY created_at DESC"
    
    query += " LIMIT 20"
    
    cursor.execute(query, params)
    results = cursor.fetchall()
    
    if not results:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔔 Подписаться", callback_data=f"sub_{data.get('brand', '')}_{data.get('model', '')}_{data.get('part', '')}_{data.get('city', '')}")]
        ])
        await callback.message.answer("❌ Ничего не найдено. Подписаться на появление?", reply_markup=keyboard)
    else:
        await callback.message.answer(f"🔍 Найдено {len(results)} объявлений:")
        for ad in results:
            cursor.execute("UPDATE ads SET views = views + 1 WHERE id=?", (ad[0],))
            conn.commit()
            
            is_premium = ad[10] and datetime.fromisoformat(ad[10]) > datetime.now() if ad[10] else False
            premium_mark = "💎 " if is_premium else ""
            no_photo_mark = " (без фото)" if ad[12] == 0 else ""
            
            rating, _ = get_seller_rating(ad[9])
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📩 Связаться с продавцом", callback_data=f"contact_{ad[9]}_{ad[0]}")],
                [InlineKeyboardButton(text="⭐ Оценить продавца", callback_data=f"rate_seller_{ad[9]}_{ad[0]}")]
            ])
            
            if ad[8]:
                await bot.send_photo(callback.message.chat.id, ad[8],
                    caption=f"{premium_mark}🚗 {ad[1]} {ad[2]} ({ad[3]})\n"
                            f"🔧 {ad[4]}\n"
                            f"💰 {ad[5]} ₽\n"
                            f"📍 {ad[6]}\n"
                            f"📝 {ad[7]}{no_photo_mark}\n"
                            f"⭐ Рейтинг продавца: {rating}",
                    reply_markup=keyboard)
            else:
                await callback.message.answer(
                    f"{premium_mark}🚗 {ad[1]} {ad[2]} ({ad[3]})\n"
                    f"🔧 {ad[4]}\n"
                    f"💰 {ad[5]} ₽\n"
                    f"📍 {ad[6]}\n"
                    f"📝 {ad[7]}{no_photo_mark}\n"
                    f"⭐ Рейтинг продавца: {rating}",
                    reply_markup=keyboard
                )
    
    await state.clear()
    await callback.message.answer("Что дальше?", reply_markup=main_menu())
    await callback.answer()

# ========== ПОДПИСКА ==========
@dp.callback_query(F.data.startswith("sub_"))
async def create_sub(callback: CallbackQuery):
    parts = callback.data.split("_", 4)
    if len(parts) == 5:
        _, brand, model, part, city = parts
    else:
        _, brand, model, part = parts
        city = ""
    
    cursor.execute("INSERT OR IGNORE INTO subs (user_id, brand, model, part, city) VALUES (?, ?, ?, ?, ?)",
                   (callback.from_user.id, brand, model, part, city))
    conn.commit()
    await callback.message.answer(f"✅ Подписка создана! Пришлём уведомление, когда появится {brand} {model} — {part}" + (f" в городе {city}" if city else ""))
    await callback.answer()

# ========== АНОНИМНОЕ ОБЩЕНИЕ ==========
@dp.callback_query(F.data.startswith("contact_"))
async def contact_seller_anonymous(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split("_")
    seller_id = int(parts[1])
    ad_id = int(parts[2])
    
    await callback.message.answer(
        "✍️ Напишите ваше сообщение продавцу.\n"
        "Оно будет отправлено анонимно через бота.\n\n"
        "Для отмены нажмите /cancel"
    )
    await state.update_data(seller_id=seller_id, ad_id=ad_id)
    await state.set_state("waiting_message_to_seller")
    await callback.answer()

@dp.message(State("waiting_message_to_seller"))
async def forward_to_seller(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Отправка сообщения отменена.")
        return
    
    data = await state.get_data()
    seller_id = data.get("seller_id")
    ad_id = data.get("ad_id")
    
    cursor.execute("SELECT brand, model, part FROM ads WHERE id=?", (ad_id,))
    ad = cursor.fetchone()
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💬 Ответить покупателю", callback_data=f"reply_buyer_{message.from_user.id}_{ad_id}")]
    ])
    
    await bot.send_message(
        seller_id,
        f"📨 *Новое сообщение о вашем объявлении!*\n\n"
        f"🚗 {ad[0]} {ad[1]} — {ad[2]}\n\n"
        f"💬 Сообщение: {message.text}",
        reply_markup=keyboard,
        parse_mode="Markdown"
    )
    await message.answer("✅ Сообщение отправлено продавцу. Он ответит вам сюда.")
    await state.clear()

@dp.callback_query(F.data.startswith("reply_buyer_"))
async def reply_to_buyer(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split("_")
    buyer_id = int(parts[2])
    ad_id = int(parts[3])
    
    await callback.message.answer(
        "✍️ Введите ответ для покупателя:\n\nДля отмены нажмите /cancel"
    )
    await state.update_data(reply_to_buyer=buyer_id, ad_id=ad_id)
    await state.set_state("waiting_reply_to_buyer")
    await callback.answer()

@dp.message(State("waiting_reply_to_buyer"))
async def send_reply_to_buyer(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Отправка ответа отменена.")
        return
    
    data = await state.get_data()
    buyer_id = data.get("reply_to_buyer")
    ad_id = data.get("ad_id")
    
    cursor.execute("SELECT brand, model, part FROM ads WHERE id=?", (ad_id,))
    ad = cursor.fetchone()
    
    await bot.send_message(
        buyer_id,
        f"📨 *Ответ от продавца*\n\n"
        f"🚗 {ad[0]} {ad[1]} — {ad[2]}\n\n"
        f"💬 {message.text}",
        parse_mode="Markdown"
    )
    await message.answer("✅ Ответ отправлен покупателю.")
    await state.clear()

# ========== СВЯЗЬ С АДМИНОМ ==========
@dp.callback_query(F.data == "contact_admin")
async def contact_admin(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer(
        "✍️ Напишите ваше сообщение для администратора.\n\n"
        "Для отмены нажмите /cancel"
    )
    await state.set_state("waiting_admin_message")
    await callback.answer()

@dp.message(State("waiting_admin_message"))
async def forward_to_admin(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Отправка сообщения отменена.")
        return
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📩 Ответить", callback_data=f"reply_user_{message.from_user.id}")]
    ])
    await bot.send_message(
        ADMIN_ID,
        f"📨 *Новое сообщение от пользователя* (ID: `{message.from_user.id}`)\n\n"
        f"💬 {message.text}",
        reply_markup=keyboard,
        parse_mode="Markdown"
    )
    await message.answer("✅ Сообщение отправлено администратору. Ответ придёт сюда.")
    await state.clear()

@dp.callback_query(F.data.startswith("reply_user_"))
async def reply_to_user(callback: CallbackQuery, state: FSMContext):
    user_id = int(callback.data.split("_")[2])
    await callback.message.answer(
        f"✍️ Введите ответ для пользователя (ID: {user_id}):\n\n"
        f"Для отмены нажмите /cancel"
    )
    await state.update_data(reply_to_user=user_id)
    await state.set_state("waiting_admin_reply")
    await callback.answer()

@dp.message(State("waiting_admin_reply"))
async def send_admin_reply(message: Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Отправка ответа отменена.")
        return
    
    data = await state.get_data()
    user_id = data.get("reply_to_user")
    
    await bot.send_message(
        user_id,
        f"📨 *Ответ от администратора:*\n\n{message.text}",
        parse_mode="Markdown"
    )
    await message.answer("✅ Ответ отправлен пользователю.")
    await state.clear()

# ========== РЕДАКТИРОВАНИЕ ==========
@dp.callback_query(F.data.startswith("edit_"))
async def edit_start(callback: CallbackQuery, state: FSMContext):
    ad_id = int(callback.data.split("_")[1])
    await state.update_data(ad_id=ad_id)
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 Цена", callback_data="edit_price")],
        [InlineKeyboardButton(text="📝 Описание", callback_data="edit_desc")],
        [InlineKeyboardButton(text="📸 Фото", callback_data="edit_photo")],
        [InlineKeyboardButton(text="🚫 Отмена", callback_data="edit_cancel")]
    ])
    await callback.message.answer("Что хотите изменить?", reply_markup=keyboard)
    await state.set_state(EditState.field)
    await callback.answer()

@dp.callback_query(EditState.field, F.data.startswith("edit_"))
async def edit_field(callback: CallbackQuery, state: FSMContext):
    field = callback.data.split("_")[1]
    if field == "cancel":
        await state.clear()
        await callback.message.answer("Редактирование отменено")
        await callback.answer()
        return
    
    await state.update_data(field=field)
    
    if field == "price":
        await callback.message.answer("Введите новую цену:")
    elif field == "desc":
        await callback.message.answer("Введите новое описание:")
    elif field == "photo":
        await callback.message.answer("Отправьте новое фото:")
    
    await state.set_state(EditState.new_value)
    await callback.answer()

@dp.message(EditState.new_value)
async def edit_save(message: Message, state: FSMContext):
    data = await state.get_data()
    ad_id = data['ad_id']
    field = data['field']
    new_value = message.text
    
    if field == "price":
        try:
            new_value = int(new_value)
            cursor.execute("UPDATE ads SET price = ? WHERE id=? AND user_id=?", (new_value, ad_id, message.from_user.id))
        except:
            await message.answer("❌ Введите число!")
            return
    elif field == "desc":
        cursor.execute("UPDATE ads SET description = ? WHERE id=? AND user_id=?", (new_value, ad_id, message.from_user.id))
    elif field == "photo":
        if message.photo:
            cursor.execute("UPDATE ads SET photo_id = ?, has_photo = 1 WHERE id=? AND user_id=?", (message.photo[-1].file_id, ad_id, message.from_user.id))
        else:
            await message.answer("❌ Отправьте фото!")
            return
    
    conn.commit()
    await message.answer("✅ Объявление обновлено!")
    await state.clear()

# ========== ПРЕМИУМ ==========
@dp.callback_query(F.data.startswith("premium_"))
async def make_premium(callback: CallbackQuery):
    ad_id = int(callback.data.split("_")[1])
    cursor.execute("UPDATE ads SET premium_until = datetime('now', '+7 days') WHERE id=? AND user_id=?", 
                   (ad_id, callback.from_user.id))
    conn.commit()
    await callback.message.answer("💎 Объявление поднято в топ на 7 дней!")
    await callback.answer()

# ========== ПОДЕЛИТЬСЯ ==========
@dp.callback_query(F.data.startswith("share_"))
async def share_ad(callback: CallbackQuery):
    ad_id = callback.data.split("_")[1]
    share_text = f"🚗 Запчасть в продаже!\n\nСмотреть: t.me/{(await bot.get_me()).username}?start=ad_{ad_id}"
    await callback.message.answer(f"📤 Поделитесь ссылкой:\n{share_text}")
    await callback.answer()

# ========== ОЦЕНИТЬ ==========
@dp.callback_query(F.data.startswith("rate_seller_"))
async def rate_seller_start(callback: CallbackQuery):
    parts = callback.data.split("_")
    seller_id = int(parts[2])
    ad_id = int(parts[3])
    await callback.message.answer(
        "Оцените продавца по шкале от 1 до 5:",
        reply_markup=rating_keyboard(seller_id, ad_id)
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("rate_"))
async def rate_seller_save(callback: CallbackQuery):
    parts = callback.data.split("_")
    seller_id = int(parts[1])
    ad_id = int(parts[2])
    rating = int(parts[3])
    
    cursor.execute("INSERT INTO ratings (seller_id, buyer_id, ad_id, rating, created_at) VALUES (?, ?, ?, ?, ?)",
                   (seller_id, callback.from_user.id, ad_id, rating, datetime.now().isoformat()))
    conn.commit()
    
    await callback.message.answer(f"✅ Оценка {rating}⭐ сохранена! Спасибо!")
    await callback.answer()

# ========== МОИ ОБЪЯВЛЕНИЯ ==========
@dp.callback_query(F.data == "my_ads")
async def my_ads(callback: CallbackQuery):
    cursor.execute("SELECT id, brand, model, part, price, premium_until, has_photo FROM ads WHERE user_id=? AND status='active'", (callback.from_user.id,))
    ads = cursor.fetchall()
    
    if not ads:
        await callback.message.answer("📭 У вас нет активных объявлений.")
    else:
        for ad in ads:
            is_premium = ad[5] and datetime.fromisoformat(ad[5]) > datetime.now() if ad[5] else False
            premium_mark = "💎 " if is_premium else ""
            no_photo_mark = " (без фото)" if ad[6] == 0 else ""
            await callback.message.answer(
                f"{premium_mark}ID: {ad[0]} | {ad[1]} {ad[2]} | {ad[3]} | {ad[4]} ₽{no_photo_mark}",
                reply_markup=ad_actions_keyboard(ad[0], is_premium)
            )
    await callback.answer()

@dp.callback_query(F.data == "my_subs")
async def my_subs(callback: CallbackQuery):
    cursor.execute("SELECT brand, model, part, city FROM subs WHERE user_id=?", (callback.from_user.id,))
    subs = cursor.fetchall()
    
    if not subs:
        await callback.message.answer("🔔 У вас нет подписок.")
    else:
        text = "🔔 *Ваши подписки:*\n\n"
        for sub in subs:
            text += f"{sub[0]} {sub[1]} — {sub[2]}"
            if sub[3]:
                text += f" (г. {sub[3]})"
            text += "\n"
        await callback.message.answer(text, parse_mode="Markdown")
    await callback.answer()

@dp.callback_query(F.data == "my_rating")
async def my_rating(callback: CallbackQuery):
    rating, count = get_seller_rating(callback.from_user.id)
    await callback.message.answer(
        f"⭐ *Ваш рейтинг:* {rating}",
        parse_mode="Markdown"
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("delete_"))
async def delete_ad(callback: CallbackQuery):
    ad_id = int(callback.data.split("_")[1])
    cursor.execute("UPDATE ads SET status='deleted' WHERE id=? AND user_id=?", (ad_id, callback.from_user.id))
    conn.commit()
    await callback.message.answer("✅ Объявление удалено")
    await callback.answer()

@dp.callback_query(F.data == "ignore")
async def ignore_callback(callback: CallbackQuery):
    await callback.answer()

# ========== ЗАПУСК ==========
async def main():
    await set_commands()
    print("🤖 Бот запущен!")
    print("✨ Все функции активированы!")
    print(f"📊 Максимум объявлений на пользователя: {MAX_ADS_PER_USER}")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())