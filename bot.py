import os, math, asyncio, logging
from aiohttp import web
from aiogram import Bot, Dispatcher, Router, F
from aiogram.types import Message, CallbackQuery, InputMediaVideo, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, CommandObject, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.keyboard import InlineKeyboardBuilder
from database import db

logging.basicConfig(level=logging.INFO)
BOT_TOKEN = os.getenv("9220002256:AAE079x9B7OGhRnYRwm7P-rOX9o8Ec1DqXE")
MAIN_CH = int(os.getenv("-1006051512652", 0))
ADMIN_USER = os.getenv("@eennvvyyy1", "@admin")
ADMINS = [int(x) for x in os.getenv("6239550580", "").split(",") if x.strip().isdigit()]

class Form(StatesGroup):
    m_vid, m_code, m_title, m_desc, m_genre, m_year, m_qual = [State() for _ in range(7)]
    s_code, s_title, s_desc, s_genre, s_year, s_qual, s_eps = [State() for _ in range(7)]
    e_code, e_val, e_ep, d_code, ch_link, bc_msg, bc_ok, search = [State() for _ in range(8)]

def user_kb():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="🔍 Nomi bo'yicha qidirish"), KeyboardButton(text="🔥 Top 10 kinolar")],
        [KeyboardButton(text="🎲 Tasodifiy kino"), KeyboardButton(text="👨‍💻 Admin")]
    ], resize_keyboard=True)

def admin_kb():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="🎬 Kino qo'shish"), KeyboardButton(text="📺 Serial qo'shish")],
        [KeyboardButton(text="✏️ Tahrirlash"), KeyboardButton(text="🗑 O'chirish")],
        [KeyboardButton(text="📢 Kanallar"), KeyboardButton(text="📊 Statistika")],
        [KeyboardButton(text="📨 Reklama"), KeyboardButton(text="🔙 Chiqish")]
    ], resize_keyboard=True)

def cancel_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="❌ Bekor qilish")]], resize_keyboard=True)

def skip_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="⏭ O'tkazib yuborish")], [KeyboardButton(text="❌ Bekor qilish")]], resize_keyboard=True)

def ep_done_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="✅ Saqlash va tugatish")], [KeyboardButton(text="❌ Bekor qilish")]], resize_keyboard=True)

def eps_inline(code: int, eps: list, bot_user: str, cur: int = 1, page: int = 1):
    pages = max(1, math.ceil(len(eps) / 28))
    page = max(1, min(page, pages))
    b = InlineKeyboardBuilder()
    for ep in eps[(page-1)*28 : page*28]:
        n = ep["episode_num"]
        b.button(text=f"▶️ {n}" if n == cur else f"{n}", callback_data=f"ep:{code}:{n}:{page}")
    b.adjust(7)
    if pages > 1:
        b.row(
            InlineKeyboardButton(text="⬅️", callback_data=f"pg:{code}:{cur}:{page-1 if page>1 else pages}"),
            InlineKeyboardButton(text=f"• {page}/{pages} •", callback_data="none"),
            InlineKeyboardButton(text="➡️", callback_data=f"pg:{code}:{cur}:{page+1 if page<pages else 1}")
        )
    if len(eps) > 1:
        b.row(InlineKeyboardButton(text="⚡ Barcha qismni yuklab olish", callback_data=f"all:{code}"))
    b.row(InlineKeyboardButton(text="↗️ Ulashish", url=f"https://t.me{bot_user}?start={code}"))
    return b.as_markup()

def sub_inline(chs: list, code: str = "none"):
    b = InlineKeyboardBuilder()
    for c in chs:
        b.button(text=f"➕ {c['title']}", url=c["invite_link"])
    b.button(text="✅ Tekshirish", callback_data=f"sub:{code}")
    b.adjust(1)
    return b.as_markup()
admin = Router()
is_adm = lambda uid: uid in ADMINS

@admin.message(F.text == "❌ Bekor qilish")
async def stop_act(m: Message, state: FSMContext):
    if is_adm(m.from_user.id) and await state.get_state():
        await state.clear()
        await m.answer("🛑 To'xtatildi.", reply_markup=admin_kb())

@admin.message(Command("admin"))
async def adm_start(m: Message, state: FSMContext):
    if is_adm(m.from_user.id):
        await state.clear()
        await m.answer("👨‍💻 **Admin panel:**", reply_markup=admin_kb(), parse_mode="Markdown")

@admin.message(F.text == "🔙 Chiqish")
async def adm_exit(m: Message, state: FSMContext):
    if is_adm(m.from_user.id):
        await state.clear()
        await m.answer("🏠 Asosiy menyu:", reply_markup=user_kb())

@admin.message(F.text == "🎬 Kino qo'shish")
async def m_1(m: Message, state: FSMContext):
    if is_adm(m.from_user.id):
        await state.set_state(Form.m_vid)
        await m.answer("🎬 **Kino videosini yuboring:**", reply_markup=cancel_kb(), parse_mode="Markdown")

@admin.message(Form.m_vid, F.video)
async def m_2(m: Message, state: FSMContext):
    await state.update_data(fid=m.video.file_id)
    await state.set_state(Form.m_code)
    await m.answer("🔢 **Kod kiriting** (yoki Skip):", reply_markup=skip_kb(), parse_mode="Markdown")

@admin.message(Form.m_code)
async def m_3(m: Message, state: FSMContext):
    if m.text == "⏭ O'tkazib yuborish": code = await db.free_code()
    elif m.text and m.text.isdigit() and not await db.code_exists(int(m.text)): code = int(m.text)
    else: return await m.answer("⚠️ Band yoki xato kod! Qayta kiriting:")
    await state.update_data(code=code)
    await state.set_state(Form.m_title)
    await m.answer(f"✅ Kod: `{code}`\n📝 **Nomini kiriting:**", reply_markup=cancel_kb(), parse_mode="Markdown")

@admin.message(Form.m_title)
async def m_4(m: Message, state: FSMContext):
    await state.update_data(title=m.text)
    await state.set_state(Form.m_desc)
    await m.answer("📄 **Tavsif kiriting:**", reply_markup=skip_kb(), parse_mode="Markdown")

@admin.message(Form.m_desc)
async def m_5(m: Message, state: FSMContext):
    await state.update_data(desc="Tavsif yo'q" if m.text == "⏭ O'tkazib yuborish" else m.text)
    await state.set_state(Form.m_genre)
    await m.answer("🎭 **Janrini kiriting:**", reply_markup=skip_kb(), parse_mode="Markdown")

@admin.message(Form.m_genre)
async def m_6(m: Message, state: FSMContext):
    await state.update_data(genre="Kiritilmagan" if m.text == "⏭ O'tkazib yuborish" else m.text)
    await state.set_state(Form.m_year)
    await m.answer("📅 **Yilini kiriting:**", reply_markup=skip_kb(), parse_mode="Markdown")

@admin.message(Form.m_year)
async def m_7(m: Message, state: FSMContext):
    await state.update_data(year="Kiritilmagan" if m.text == "⏭ O'tkazib yuborish" else m.text)
    await state.set_state(Form.m_qual)
    await m.answer("💿 **Sifatini kiriting:**", reply_markup=skip_kb(), parse_mode="Markdown")

@admin.message(Form.m_qual)
async def m_8(m: Message, state: FSMContext):
    q = "HD" if m.text == "⏭ O'tkazib yuborish" else m.text
    d = await state.get_data()
    await db.add_movie(d["code"], False, d["fid"], d["title"], d["desc"], d["genre"], d["year"], q)
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📤 Kanalga post tashlash", callback_data=f"post:{d['code']}")]])
    await m.answer(f"✅ **Saqlandi!** Kodi: `{d['code']}`", reply_markup=admin_kb(), parse_mode="Markdown")
    await m.answer("Kanalga post chiqarasizmi?", reply_markup=kb)

@admin.message(F.text == "📺 Serial qo'shish")
async def s_1(m: Message, state: FSMContext):
    if is_adm(m.from_user.id):
        await state.set_state(Form.s_code)
        await m.answer("🔢 **Serial kodini kiriting** (yoki Skip):", reply_markup=skip_kb(), parse_mode="Markdown")

@admin.message(Form.s_code)
async def s_2(m: Message, state: FSMContext):
    if m.text == "⏭ O'tkazib yuborish": code = await db.free_code()
    elif m.text and m.text.isdigit() and not await db.code_exists(int(m.text)): code = int(m.text)
    else: return await m.answer("⚠️ Band yoki xato kod!")
    await state.update_data(code=code, eps=[])
    await state.set_state(Form.s_title)
    await m.answer(f"✅ Kod: `{code}`\n📝 **Serial nomini kiriting:**", reply_markup=cancel_kb(), parse_mode="Markdown")

@admin.message(Form.s_title)
async def s_3(m: Message, state: FSMContext):
    await state.update_data(title=m.text)
    await state.set_state(Form.s_desc)
    await m.answer("📄 **Tavsif kiriting:**", reply_markup=skip_kb(), parse_mode="Markdown")

@admin.message(Form.s_desc)
async def s_4(m: Message, state: FSMContext):
    await state.update_data(desc="Tavsif yo'q" if m.text == "⏭ O'tkazib yuborish" else m.text)
    await state.set_state(Form.s_genre)
    await m.answer("🎭 **Janrini kiriting:**", reply_markup=skip_kb(), parse_mode="Markdown")

@admin.message(Form.s_genre)
async def s_5(m: Message, state: FSMContext):
    await state.update_data(genre="Kiritilmagan" if m.text == "⏭ O'tkazib yuborish" else m.text)
    await state.set_state(Form.s_year)
    await m.answer("📅 **Yilini kiriting:**", reply_markup=skip_kb(), parse_mode="Markdown")

@admin.message(Form.s_year)
async def s_6(m: Message, state: FSMContext):
    await state.update_data(year="Kiritilmagan" if m.text == "⏭ O'tkazib yuborish" else m.text)
    await state.set_state(Form.s_qual)
    await m.answer("💿 **Sifatini kiriting:**", reply_markup=skip_kb(), parse_mode="Markdown")

@admin.message(Form.s_qual)
async def s_7(m: Message, state: FSMContext):
    await state.update_data(qual="HD" if m.text == "⏭ O'tkazib yuborish" else m.text)
    await state.set_state(Form.s_eps)
    await m.answer("📹 **1-qismdan boshlab videolarni ketma-ket yuboring:**", reply_markup=ep_done_kb(), parse_mode="Markdown")

@admin.message(Form.s_eps, F.video)
async def s_ep_add(m: Message, state: FSMContext):
    d = await state.get_data()
    eps = d.get("eps", [])
    eps.append((len(eps)+1, m.video.file_id))
    await state.update_data(eps=eps)
    await m.answer(f"✅ **{len(eps)}-qism** qabul qilindi!", parse_mode="Markdown")

@admin.message(Form.s_eps, F.text == "✅ Saqlash va tugatish")
async def s_done(m: Message, state: FSMContext):
    d = await state.get_data()
    eps = d.get("eps", [])
    if not eps: return await m.answer("⚠️ Kamida 1 ta qism yuboring!")
    await db.add_movie(d["code"], True, eps[0][1], d["title"], d["desc"], d["genre"], d["year"], d["qual"])
    for n, fid in eps: await db.add_ep(d["code"], n, fid)
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📤 Kanalga post tashlash", callback_data=f"post:{d['code']}")]])
    await m.answer(f"✅ **Serial saqlandi!** ({len(eps)} qism) Kodi: `{d['code']}`", reply_markup=admin_kb(), parse_mode="Markdown")
    await m.answer("Kanalga post chiqarasizmi?", reply_markup=kb)
@admin.callback_query(F.data.startswith("post:"))
async def post_ask(c: CallbackQuery, state: FSMContext):
    if not MAIN_CH: return await c.answer("⚠️ MAIN_CHANNEL_ID kiritilmagan!", show_alert=True)
    await state.set_state(Form.e_val)
    await state.update_data(p_code=int(c.data.split(":")[1]), is_post=True)
    await c.message.answer("🖼 **Post uchun rasm yuboring** (yoki Skip):", reply_markup=skip_kb(), parse_mode="Markdown")
    await c.answer()

@admin.message(F.text == "✏️ Tahrirlash")
async def edit_start(m: Message, state: FSMContext):
    if is_adm(m.from_user.id):
        await state.set_state(Form.e_code)
        await m.answer("✏️ **Kino/Serial kodini kiriting:**", reply_markup=cancel_kb(), parse_mode="Markdown")

@admin.message(Form.e_code)
async def edit_find(m: Message, state: FSMContext):
    if not (m.text and m.text.isdigit()): return await m.answer("⚠️ Faqat raqam kiriting:")
    code = int(m.text)
    mov = await db.get_movie(code, inc=False)
    if not mov: return await m.answer("❌ Topilmadi:")
    await state.clear()
    b = InlineKeyboardBuilder()
    for k, v in [("title","📝 Nom"), ("description","📄 Tavsif"), ("genre","🎭 Janr"), ("year","📅 Yil"), ("quality","💿 Sifat")]:
        b.button(text=v, callback_data=f"ef:{code}:{k}")
    if mov["is_serial"]: b.button(text="➕ Yangi qism", callback_data=f"ea:{code}")
    b.button(text="❌ Yopish", callback_data="cls")
    b.adjust(2)
    await m.answer(f"📌 **{mov['title']}**\n📄 {mov['description']}\nNimani o'zgartiramiz?", reply_markup=b.as_markup(), parse_mode="Markdown")
    await m.answer("Admin menyu:", reply_markup=admin_kb())

@admin.callback_query(F.data.startswith("ef:"))
async def edit_field_ask(c: CallbackQuery, state: FSMContext):
    _, code, field = c.data.split(":")
    await state.set_state(Form.e_val)
    await state.update_data(e_code=int(code), e_field=field, is_post=False)
    await c.message.answer("✍️ **Yangi matnni yuboring:**", reply_markup=cancel_kb(), parse_mode="Markdown")
    await c.answer()

@admin.message(Form.e_val)
async def edit_or_post_save(m: Message, state: FSMContext, bot: Bot):
    d = await state.get_data()
    if d.get("is_post"):
        code = d["p_code"]
        mov = await db.get_movie(code, inc=False)
        eps = await db.get_eps(code) if mov["is_serial"] else []
        me = await bot.get_me()
        ep_t = f"★ Qism: {len(eps)}\n" if mov["is_serial"] else ""
        cap = f"**{mov['title']}**\n\n{ep_t}★ {mov['description']}\n★ Janr: {mov['genre']} | Sifat: {mov['quality']}\n👁 Kod: `{code}`"
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📥 Yuklab olish", url=f"https://t.me{me.username}?start={code}")]])
        if m.photo: await bot.send_photo(MAIN_CH, m.photo[-1].file_id, caption=cap, reply_markup=kb, parse_mode="Markdown")
        else: await bot.send_message(MAIN_CH, cap, reply_markup=kb, parse_mode="Markdown")
        await state.clear()
        return await m.answer("✅ **Post kanalga joylandi!**", reply_markup=admin_kb(), parse_mode="Markdown")

    await db.update_field(d["e_code"], d["e_field"], m.text)
    await state.clear()
    await m.answer("✅ **Yangilandi!**", reply_markup=admin_kb(), parse_mode="Markdown")

@admin.callback_query(F.data.startswith("ea:"))
async def add_ep_ask(c: CallbackQuery, state: FSMContext):
    code = int(c.data.split(":")[1])
    nxt = len(await db.get_eps(code)) + 1
    await state.set_state(Form.e_ep)
    await state.update_data(e_code=code, nxt=nxt)
    await c.message.answer(f"📹 **{nxt}-qism videosini yuboring:**", reply_markup=cancel_kb(), parse_mode="Markdown")
    await c.answer()

@admin.message(Form.e_ep, F.video)
async def add_ep_save(m: Message, state: FSMContext):
    d = await state.get_data()
    await db.add_ep(d["e_code"], d["nxt"], m.video.file_id)
    await state.update_data(nxt=d["nxt"]+1)
    await m.answer(f"✅ **{d['nxt']}-qism qo'shildi!** Yana yuboring yoki Bekor qilish bosing.", parse_mode="Markdown")

@admin.message(F.text == "📢 Kanallar")
async def ch_menu(m: Message):
    if is_adm(m.from_user.id):
        chs = await db.get_chs()
        b = InlineKeyboardBuilder()
        for c in chs: b.button(text=f"🗑 {c['title']}", callback_data=f"dch:{c['channel_id']}")
        b.button(text="➕ Kanal qo'shish (Link)", callback_data="ach")
        b.adjust(1)
        await m.answer(f"📢 **Kanallar ({len(chs)} ta):**", reply_markup=b.as_markup(), parse_mode="Markdown")

@admin.callback_query(F.data == "ach")
async def ch_add_ask(c: CallbackQuery, state: FSMContext):
    await state.set_state(Form.ch_link)
    await c.message.answer("🔗 **Kanal linkini yuboring** (`@kanal` yoki `https://t.mekanal`):\n_(Yopiq kanal: `-100123456, https://t.me+...`)_", reply_markup=cancel_kb(), parse_mode="Markdown")
    await c.answer()

@admin.message(Form.ch_link)
async def ch_add_save(m: Message, state: FSMContext, bot: Bot):
    txt = m.text.strip()
    try:
        if "," in txt:
            cid, link = [x.strip() for x in txt.split(",", 1)]
            chat = await bot.get_chat(int(cid))
        else:
            u = txt.replace("https://t.me", "").replace("@", "").strip("/")
            chat = await bot.get_chat(f"@{u}")
            link = f"https://t.me{u}"
        await db.add_ch(chat.id, chat.title, link)
        await state.clear()
        await m.answer(f"✅ **{chat.title}** qo'shildi!", reply_markup=admin_kb(), parse_mode="Markdown")
    except Exception as e:
        await m.answer(f"❌ **Xato!** Bot kanalda admin emas:\n`{e}`", parse_mode="Markdown")

@admin.callback_query(F.data.startswith("dch:"))
async def ch_del(c: CallbackQuery):
    await db.del_ch(int(c.data.split(":")[1]))
    await c.message.delete()
    await c.answer("🗑 O'chirildi!")

@admin.message(F.text == "🗑 O'chirish")
async def del_ask(m: Message, state: FSMContext):
    if is_adm(m.from_user.id):
        await state.set_state(Form.d_code)
        await m.answer("🗑 **O'chiriladigan kodni kiriting:**", reply_markup=cancel_kb(), parse_mode="Markdown")

@admin.message(Form.d_code)
async def del_done(m: Message, state: FSMContext):
    if m.text and m.text.isdigit():
        ok = await db.del_movie(int(m.text))
        await state.clear()
        await m.answer("✅ O'chirildi!" if ok else "❌ Topilmadi.", reply_markup=admin_kb())

@admin.message(F.text == "📊 Statistika")
async def show_stat(m: Message):
    if is_adm(m.from_user.id):
        u, t, mov = await db.stats()
        await m.answer(f"📊 **Statistika:**\n👥 Jami: **{u}**\n🆕 Bugun: **{t}**\n🎬 Kinolar: **{mov}**", parse_mode="Markdown")

@admin.message(F.text == "📨 Reklama")
async def bc_ask(m: Message, state: FSMContext):
    if is_adm(m.from_user.id):
        await state.set_state(Form.bc_msg)
        await m.answer("📨 **Reklama xabarini yuboring:**", reply_markup=cancel_kb(), parse_mode="Markdown")

@admin.message(Form.bc_msg)
async def bc_conf(m: Message, state: FSMContext):
    await state.update_data(mid=m.message_id, cid=m.chat.id)
    await state.set_state(Form.bc_ok)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ Yuborish", callback_data="bcy"), InlineKeyboardButton(text="❌ Yo'q", callback_data="bcn")]])
    await m.answer("👆 Barchaga yuborilsinmi?", reply_markup=kb)

@admin.callback_query(Form.bc_ok, F.data == "bcn")
async def bc_no(c: CallbackQuery, state: FSMContext):
    await state.clear()
    await c.message.delete()
    await c.message.answer("❌ Bekor qilindi.", reply_markup=admin_kb())

@admin.callback_query(Form.bc_ok, F.data == "bcy")
async def bc_yes(c: CallbackQuery, state: FSMContext, bot: Bot):
    d = await state.get_data()
    await state.clear()
    await c.message.edit_text("⏳ **Yuborilmoqda...**")
    s = 0
    for uid in await db.get_users():
        try:
            await bot.copy_message(uid, d["cid"], d["mid"])
            s += 1
            await asyncio.sleep(0.05)
        except Exception: pass
    await c.message.answer(f"✅ **{s} ta** odamga yuborildi!", reply_markup=admin_kb(), parse_mode="Markdown")

@admin.callback_query(F.data == "cls")
async def cls_msg(c: CallbackQuery): await c.message.delete()
user = Router()

async def check_sub(bot: Bot, uid: int):
    res = []
    for c in await db.get_chs():
        try:
            st = (await bot.get_chat_member(c["channel_id"], uid)).status
            if st in ["left", "kicked"]: res.append(c)
        except Exception: pass
    return res

async def send_content(m: Message, code: int, bot_u: str):
    mov = await db.get_movie(code, inc=True)
    if not mov: return await m.answer("❌ **Bunday kodli kino yoki serial topilmadi.**", parse_mode="Markdown")
    if not mov["is_serial"]:
        cap = f"🎬 **{mov['title']}**\n────────────────────\n★ **Janr:** {mov['genre']}\n★ **Yil:** {mov['year']} | **Sifat:** {mov['quality']}\n★ **Tavsif:** {mov['description']}\n────────────────────\n👁 **Kod:** `{code}` | 📥 **Yuklashlar:** {mov['views']} ta\n🤖 @{bot_u}"
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="↗️ Ulashish", url=f"https://t.me{bot_u}?start={code}")]])
        await m.answer_video(mov["file_id"], caption=cap, reply_markup=kb, parse_mode="Markdown")
    else:
        eps = await db.get_eps(code)
        if not eps: return await m.answer("⚠️ Qismlar hali yuklanmagan.")
        cap = f"📺 **{mov['title']}**\n────────────────────\n★ **Qism:** `1 / {len(eps)}`\n★ **Janr:** {mov['genre']} | **Sifat:** {mov['quality']}\n★ **Ma'lumot:** {mov['description']}\n────────────────────\n👁 **Kod:** `{code}` | 📥 **Yuklashlar:** {mov['views']} ta\n🤖 @{bot_u}"
        await m.answer_video(eps[0]["file_id"], caption=cap, reply_markup=eps_inline(code, eps, bot_u, 1, 1), parse_mode="Markdown")

@user.message(CommandStart())
async def start_cmd(m: Message, command: CommandObject, state: FSMContext, bot: Bot):
    await state.clear()
    await db.add_user(m.from_user.id)
    code = command.args if (command.args and command.args.isdigit()) else "none"
    ns = await check_sub(bot, m.from_user.id)
    if ns:
        return await m.answer("👋 **Assalomu alaykum!**\n❗️ Kinoni olish uchun kanallarga obuna bo'ling:", reply_markup=sub_inline(ns, code), parse_mode="Markdown")
    if code != "none":
        return await send_content(m, int(code), (await bot.get_me()).username)
    await m.answer(f"👋 **Salom, {m.from_user.first_name}!**\n🎬 **Kino yoki serial kodini kiriting:**", reply_markup=user_kb(), parse_mode="Markdown")

@user.callback_query(F.data.startswith("sub:"))
async def sub_verify(c: CallbackQuery, bot: Bot):
    code = c.data.split(":")[1]
    if await check_sub(bot, c.from_user.id):
        return await c.answer("❌ Hali barcha kanallarga obuna bo'lmadingiz!", show_alert=True)
    await c.message.delete()
    if code != "none":
        await send_content(c.message, int(code), (await bot.get_me()).username)
    else:
        await c.message.answer("✅ **Obuna tasdiqlandi!**\n🎬 Kino kodini kiriting:", reply_markup=user_kb(), parse_mode="Markdown")

@user.callback_query(F.data.startswith("ep:"))
async def ep_switch(c: CallbackQuery, bot: Bot):
    _, code, ep, pg = [int(x) if i > 0 else x for i, x in enumerate(c.data.split(":"))]
    eps = await db.get_eps(code)
    fid = next((x["file_id"] for x in eps if x["episode_num"] == ep), None)
    if not fid: return await c.answer("⚠️ Topilmadi.")
    mov = await db.get_movie(code, inc=False)
    bot_u = (await bot.get_me()).username
    cap = f"📺 **{mov['title']}**\n────────────────────\n★ **Qism:** `{ep} / {len(eps)}`\n★ **Janr:** {mov['genre']} | **Sifat:** {mov['quality']}\n★ **Ma'lumot:** {mov['description']}\n────────────────────\n👁 **Kod:** `{code}` | 📥 **Yuklashlar:** {mov['views']} ta\n🤖 @{bot_u}"
    try:
        await c.message.edit_media(InputMediaVideo(media=fid, caption=cap, parse_mode="Markdown"), reply_markup=eps_inline(code, eps, bot_u, ep, pg))
    except Exception: await c.answer(f"{ep}-qismdasiz!")

@user.callback_query(F.data.startswith("pg:"))
async def pg_switch(c: CallbackQuery, bot: Bot):
    _, code, cur, pg = [int(x) if i > 0 else x for i, x in enumerate(c.data.split(":"))]
    await c.message.edit_reply_markup(reply_markup=eps_inline(code, await db.get_eps(code), (await bot.get_me()).username, cur, pg))
    await c.answer()

@user.callback_query(F.data.startswith("all:"))
async def dl_all(c: CallbackQuery):
    code = int(c.data.split(":")[1])
    mov = await db.get_movie(code, inc=False)
    await c.answer("⚡ Barcha qismlar yuborilmoqda...")
    for ep in await db.get_eps(code):
        try:
            await c.message.answer_video(ep["file_id"], caption=f"📺 **{mov['title']}** — `{ep['episode_num']}-qism`", parse_mode="Markdown")
            await asyncio.sleep(0.3)
        except Exception: pass

@user.callback_query(F.data == "none")
async def ign(c: CallbackQuery): await c.answer()

@user.message(F.text == "🎲 Tasodifiy kino")
async def rnd_mov(m: Message, bot: Bot):
    if ns := await check_sub(bot, m.from_user.id): return await m.answer("❗️ Obuna bo'ling:", reply_markup=sub_inline(ns))
    mov = await db.random_movie()
    if mov: await send_content(m, mov["code"], (await bot.get_me()).username)
    else: await m.answer("📭 Bazada kinolar yo'q.")

@user.message(F.text == "🔥 Top 10 kinolar")
async def top_mov(m: Message, bot: Bot):
    if ns := await check_sub(bot, m.from_user.id): return await m.answer("❗️ Obuna bo'ling:", reply_markup=sub_inline(ns))
    res = await db.top_movies()
    if not res: return await m.answer("📭 Bazada kinolar yo'q.")
    txt = "🏆 **Top 10 kino va seriallar:**\n\n" + "\n".join([f"**{i}.** {'📺' if r['is_serial'] else '🎬'} **{r['title']}** — `{r['code']}` ({r['views']} ta)" for i, r in enumerate(res, 1)])
    await m.answer(txt, parse_mode="Markdown")

@user.message(F.text == "🔍 Nomi bo'yicha qidirish")
async def srch_ask(m: Message, state: FSMContext):
    await state.set_state(Form.search)
    await m.answer("🔍 **Kino nomini yozing:**", reply_markup=cancel_kb(), parse_mode="Markdown")

@user.message(Form.search)
async def srch_do(m: Message, state: FSMContext):
    if m.text == "❌ Bekor qilish":
        await state.clear()
        return await m.answer("🏠 Asosiy menyu:", reply_markup=user_kb())
    res = await db.search(m.text)
    await state.clear()
    if not res: return await m.answer("😔 Topilmadi.", reply_markup=user_kb())
    txt = "🔍 **Natijalar:**\n\n" + "\n".join([f"{'📺' if r['is_serial'] else '🎬'} **{r['title']}** ({r['year']}) — Kod: `{r['code']}`" for r in res])
    await m.answer(txt, reply_markup=user_kb(), parse_mode="Markdown")

@user.message(F.text == "👨‍💻 Admin")
async def adm_contact(m: Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✉️ Adminga yozish", url=f"https://t.me{ADMIN_USER.replace('@','')}")]])
    await m.answer(f"👨‍💻 **Bot administratori:** {ADMIN_USER}", reply_markup=kb, parse_mode="Markdown")

@user.message(F.text.regexp(r"^\d+$"))
async def code_msg(m: Message, bot: Bot):
    code = int(m.text)
    if ns := await check_sub(bot, m.from_user.id):
        return await m.answer("❗️ Avval kanallarga obuna bo'ling:", reply_markup=sub_inline(ns, str(code)))
    await send_content(m, code, (await bot.get_me()).username)

async def main():
    await db.connect()
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_routers(admin, user)

    app = web.Application()
    app.router.add_get("/", lambda r: web.Response(text="OK"))
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", 8080))).start()

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
