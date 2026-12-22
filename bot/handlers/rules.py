"""/rules — правила веса и габаритов по названию товара."""
import html

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from .. import packing, prices
from ..cdek import CdekClient
from ..config import Config
from ..db import Database
from ..wizard import get_prices, get_rules, ikb, main_menu, make_ctx

router = Router(name="rules")
e = html.escape

FORMAT = ("Формат — правило на строку, проверяются сверху вниз:\n"
          "<code>Название: слово1, слово2 = вес_г ДxШxВ</code>\n"
          "Слова — начала слов в названии товара («куртк» подходит к «Куртка» и «Куртки»).\n"
          "Последняя строка — коробка, если правило не подошло:\n"
          "<code>По умолчанию: вес_г Д x Ш x высота_на_1_вещь, мин N, макс N</code>\n\n"
          "Несколько вещей кладутся стопкой: длина и ширина — по самой большой, высоты складываются; "
          "выше «макс» — следующее место.")


class RulesSG(StatesGroup):
    edit = State()
    prices = State()


async def show_rules(c, edit_msg=None):
    rules = await get_rules(c)
    text = (f"📏 <b>Вес и габариты по названию товара</b>\n\n<code>{e(packing.rules_to_text(rules))}</code>\n\n"
            "Чтобы изменить — нажмите «✏️ Изменить», скопируйте текст выше, поправьте и отправьте.")
    markup = ikb([[("✏️ Изменить", "rl:edit")], [("↩️ Вернуть стандартные", "rl:reset")]])
    if edit_msg:
        await edit_msg.edit_text(text, reply_markup=markup)
    else:
        await c.send(text, markup)


@router.message(Command("rules"))
async def cmd_rules(m: Message, state: FSMContext, cdek: CdekClient, db: Database, config: Config):
    await state.clear()
    await show_rules(make_ctx(m, state, cdek, db, config))


@router.callback_query(F.data.startswith("rl:"))
async def cb_rules(cb: CallbackQuery, state: FSMContext, cdek: CdekClient, db: Database, config: Config):
    c = make_ctx(cb, state, cdek, db, config)
    await cb.answer()
    if cb.data == "rl:edit":
        await state.set_state(RulesSG.edit)
        return await cb.message.answer("Пришлите новый список правил целиком.\n\n" + FORMAT,
                                       reply_markup=ikb([[("✖️ Отмена", "wz:cancel")]]))
    if cb.data == "rl:reset":
        await db.set_setting(c.tpl_owner, "pack_rules", None)
        await show_rules(c, edit_msg=cb.message)


@router.message(RulesSG.edit, F.text)
async def msg_rules(m: Message, state: FSMContext, cdek: CdekClient, db: Database, config: Config):
    c = make_ctx(m, state, cdek, db, config)
    try:
        rules = packing.parse_rules(m.text)
    except ValueError as ex:
        return await m.answer(f"⚠️ {e(str(ex))}\n\n" + FORMAT)
    await db.set_setting(c.tpl_owner, "pack_rules", packing.rules_to_text(rules))
    await state.clear()
    await m.answer(f"✅ Сохранено правил: {len(rules.rules)}", reply_markup=main_menu())
    await show_rules(c)


# ---------------------------------------------------------------- /prices — свой прайс на упаковку
async def show_prices(c, edit_msg=None):
    pl = await get_prices(c)
    filled = sum(1 for v in pl.values() if v is not None)
    text = (f"💰 <b>Прайс на упаковку СДЭК</b> (заполнено: {filled})\n\n"
            f"<code>{e(prices.prices_to_text(pl))}</code>\n\n"
            "Цены нужны, когда калькулятор СДЭК не считает упаковку по вашему договору: тогда бот возьмёт цену "
            "отсюда — покажет её при выборе, добавит в «Итого» и в сумму с получателя. Если СДЭК цену вернул, "
            "используется цена СДЭК.\n\nЧтобы заполнить — «✏️ Изменить», скопируйте список, впишите цены "
            "из ЛК после «=» и отправьте. Пустая цена — нет в прайсе.")
    markup = ikb([[("✏️ Изменить", "pr:edit")], [("🧹 Очистить прайс", "pr:reset")]])
    if edit_msg:
        await edit_msg.edit_text(text, reply_markup=markup)
    else:
        await c.send(text, markup)


@router.message(Command("prices"))
async def cmd_prices(m: Message, state: FSMContext, cdek: CdekClient, db: Database, config: Config):
    await state.clear()
    await show_prices(make_ctx(m, state, cdek, db, config))


@router.callback_query(F.data.startswith("pr:"))
async def cb_prices(cb: CallbackQuery, state: FSMContext, cdek: CdekClient, db: Database, config: Config):
    c = make_ctx(cb, state, cdek, db, config)
    await cb.answer()
    if cb.data == "pr:edit":
        await state.set_state(RulesSG.prices)
        return await cb.message.answer("Пришлите список целиком, с ценами после «=», например:\n"
                                       "<code>Коробка M 33×25×15 = 75\nСейф-пакет А2 = 40</code>\n"
                                       "Строки без цены можно не присылать.",
                                       reply_markup=ikb([[("✖️ Отмена", "wz:cancel")]]))
    if cb.data == "pr:reset":
        await db.set_setting(c.tpl_owner, "pack_prices", None)
        await show_prices(c, edit_msg=cb.message)


@router.message(RulesSG.prices, F.text)
async def msg_prices(m: Message, state: FSMContext, cdek: CdekClient, db: Database, config: Config):
    c = make_ctx(m, state, cdek, db, config)
    try:
        pl = prices.parse_prices(m.text)
    except ValueError as ex:
        return await m.answer(f"⚠️ {e(str(ex))}")
    old = await get_prices(c)
    old.update(pl)   # присланные строки обновляют прайс, остальные цены сохраняются
    await db.set_setting(c.tpl_owner, "pack_prices", prices.prices_to_text(old))
    await state.clear()
    await m.answer(f"✅ Цен в прайсе: {len(old)}", reply_markup=main_menu())
    await show_prices(c)
