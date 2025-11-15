from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
import config
import sqlite3
from datetime import datetime, timedelta
import asyncio
from database import (
    add_deal, update_card_balance, add_turnover_to_card,
    get_all_cards, get_card_by_name,
    set_card_balance_kzt, add_card_balance_kzt,
    get_global_usdt, set_global_usdt, add_global_usdt,
    add_card, get_last_deal, delete_last_deal,
    create_session, close_session, update_daily_turnover,
    delete_card
)
from utils import parse_structured_message
from calculations import calculate_final_cost_kzt
from config import DEFAULT_FEE

router = Router()

# Храним активные карты и сессии
active_cards = {}  # user_id -> card_name
active_sessions = {}  # user_id -> session_data (start_kzt_total, start_usdt)

@router.message(Command("start"))
async def cmd_start(message: Message):
    user_id = message.from_user.id
    user_name = message.from_user.first_name
    await message.answer(f"Привет, {user_name}! Я готов к работе. Добавь карту: /add_card card1, затем выбери: /use card1.")

@router.message(Command("add_card"))
async def cmd_add_card(message: Message):
    try:
        card_name = message.text.split(maxsplit=1)[1]
        if add_card(card_name):
            await message.reply(f"Карта '{card_name}' добавлена.")
        else:
            await message.reply(f"❌ Карта '{card_name}' уже существует.")
    except IndexError:
        await message.reply("❌ Используй: /add_card <название>")

@router.message(Command("del_card"))
async def cmd_del_card(message: Message):
    try:
        card_name = message.text.split(maxsplit=1)[1]
        success, msg = delete_card(card_name)
        await message.reply(msg)
    except IndexError:
        await message.reply("❌ Используй: /del_card <название>")

@router.message(Command("use"))
async def cmd_use_card(message: Message):
    try:
        card_name = message.text.split(maxsplit=1)[1]
        user_id = message.from_user.id
        card = get_card_by_name(card_name)
        if card:
            active_cards[user_id] = card_name
            await message.reply(f"✅ Активная карта: {card_name}")
        else:
            await message.reply(f"❌ Карта '{card_name}' не найдена. Добавь её сначала: /add_card")
    except IndexError:
        await message.reply("❌ Используй: /use <название>")

@router.message(Command("cards"))
async def cmd_cards(message: Message):
    conn = sqlite3.connect('arbitrage_bot.db')
    c = conn.cursor()
    c.execute('SELECT card_name, balance_kzt, total_turnover_kzt FROM cards')
    rows = c.fetchall()
    conn.close()
    if not rows:
        await message.reply("Нет добавленных карт.")
        return
    lines = ["💳 Список карт:"]
    for card_name, kzt, turnover in rows:
        lines.append(f"• {card_name}: {kzt:.2f} KZT (оборот: {turnover:.2f} KZT)")
    await message.answer("\n".join(lines))

@router.message(Command("buyrate"))
async def cmd_buyrate(message: Message):
    try:
        rate = float(message.text.split(maxsplit=1)[1])
        config.buy_rate = rate
        await message.reply(f"Курс скупки установлен: {rate}")
    except (IndexError, ValueError):
        await message.reply("❌ Используй: /buyrate <число>")

@router.message(Command("sellrate"))
async def cmd_sellrate(message: Message):
    try:
        rate = float(message.text.split(maxsplit=1)[1])
        config.sell_rate = rate
        await message.reply(f"Курс продажи установлен: {rate}")
    except (IndexError, ValueError):
        await message.reply("❌ Используй: /sellrate <число>")

@router.message(Command("rates"))
async def cmd_rates(message: Message):
    br = f"{config.buy_rate:.2f}" if config.buy_rate is not None else "не установлен"
    sr = f"{config.sell_rate:.2f}" if config.sell_rate is not None else "не установлен"
    if config.buy_rate is not None and config.sell_rate is not None:
        spread = config.sell_rate - config.buy_rate
        if config.buy_rate > 0:
            roi_percent = (spread / config.buy_rate) * 100
            spread_text = f"\n\n📊 Спред: {spread:.2f} KZT на $1\n📈 Доходность: {roi_percent:.2f}%"
        else:
            spread_text = "\n\n❌ Не могу посчитать спред: курс скупки ≤ 0"
    else:
        spread_text = ""
    await message.answer(f"Текущие курсы:\nСкупка: {br}\nПродажа: {sr}{spread_text}")

@router.message(Command("balance"))
async def cmd_balance(message: Message):
    user_id = message.from_user.id
    card_name = active_cards.get(user_id)
    if not card_name:
        await message.reply("❌ Выбери активную карту: /use card1")
        return
    card_balance = get_card_by_name(card_name)
    if not card_balance:
        await message.reply("❌ Карта не найдена.")
        return
    kzt = card_balance[0]
    usdt = get_global_usdt()
    await message.answer(f"Баланс активной карты: {kzt:.2f} KZT\nОбщий баланс USDT: {usdt:.2f} USD")

@router.message(Command("set_kzt"))
async def cmd_set_kzt(message: Message):
    user_id = message.from_user.id
    card_name = active_cards.get(user_id)
    if not card_name:
        await message.reply("❌ Выбери активную карту: /use card1")
        return
    try:
        amount = float(message.text.split(maxsplit=1)[1])
        set_card_balance_kzt(card_name, amount)
        await message.reply(f"Баланс карты '{card_name}' установлен: {amount:.2f} KZT")
    except (IndexError, ValueError):
        await message.reply("❌ Используй: /set_kzt <число>")

@router.message(Command("add_kzt"))
async def cmd_add_kzt(message: Message):
    user_id = message.from_user.id
    card_name = active_cards.get(user_id)
    if not card_name:
        await message.reply("❌ Выбери активную карту: /use card1")
        return
    try:
        amount = float(message.text.split(maxsplit=1)[1])
        add_card_balance_kzt(card_name, amount)
        await message.reply(f"Баланс карты '{card_name}' увеличен на: {amount:.2f} KZT")
    except (IndexError, ValueError):
        await message.reply("❌ Используй: /add_kzt <число>")

@router.message(Command("set_usd"))
async def cmd_set_usd(message: Message):
    try:
        amount = float(message.text.split(maxsplit=1)[1])
        set_global_usdt(amount)
        await message.reply(f"Общий баланс USDT установлен: {amount:.2f}")
    except (IndexError, ValueError):
        await message.reply("❌ Используй: /set_usd <число>")

@router.message(Command("add_usd"))
async def cmd_add_usd(message: Message):
    try:
        amount = float(message.text.split(maxsplit=1)[1])
        add_global_usdt(amount)
        await message.reply(f"Общий баланс USDT увеличен на: {amount:.2f}")
    except (IndexError, ValueError):
        await message.reply("❌ Используй: /add_usd <число>")

@router.message(Command("help"))
async def cmd_help(message: Message):
    help_text = """
📌 Доступные команды:

/start — зарегистрироваться в боте
/add_card <название> — добавить новую карту
/del_card <название> — удалить карту (только если баланс 0)
/use <название> — выбрать активную карту
/cards — список всех карт
/buyrate <число> — установить курс скупки (например: /buyrate 90.5)
/sellrate <число> — установить курс продажи (например: /sellrate 92.0)
/rates — посмотреть текущие курсы и спред

/balance — посмотреть баланс активной карты (KZT) и общий USDT

/set_kzt <сумма> — установить баланс активной карты в тенге
/add_kzt <сумма> — пополнить баланс активной карты в тенге
/set_usd <сумма> — установить общий баланс USDT
/add_usd <сумма> — пополнить общий баланс USDT

/start_session — начать сессию (запомнить баланс)
/end_session — завершить сессию (показать профит в $)

/stat — статистика за день
/chart — график профита за 7 дней

/back — отменить последнюю сделку по активной карте

/help — показать это сообщение

📝 Как отправлять сделку:
Закуп
100$
1%

или

Продажа
150$

Курс и комиссия подставляются автоматически, если не указаны.
"""
    await message.answer(help_text)

@router.message(Command("start_session"))
async def cmd_start_session(message: Message):
    user_id = message.from_user.id
    if active_sessions.get(user_id):
        await message.reply("❌ У тебя уже есть активная сессия. Заверши её сначала: /end_session")
        return

    # Получаем суммарный баланс по всем картам
    conn = sqlite3.connect('arbitrage_bot.db')
    c = conn.cursor()
    c.execute('SELECT SUM(balance_kzt) FROM cards')
    total_kzt = c.fetchone()[0] or 0
    conn.close()

    usdt = get_global_usdt()

    active_sessions[user_id] = {
        'start_kzt_total': total_kzt,
        'start_usdt': usdt
    }

    await message.reply(f"✅ Сессия начата.\nБаланс: {total_kzt:.2f} KZT / {usdt:.2f} USDT")

@router.message(Command("end_session"))
async def cmd_end_session(message: Message):
    user_id = message.from_user.id
    session_data = active_sessions.get(user_id)
    if not session_data:
        await message.reply("❌ Нет активной сессии. Начни сессию: /start_session")
        return

    start_kzt_total = session_data['start_kzt_total']
    start_usdt = session_data['start_usdt']

    # Получаем итоговый баланс по всем картам
    conn = sqlite3.connect('arbitrage_bot.db')
    c = conn.cursor()
    c.execute('SELECT SUM(balance_kzt) FROM cards')
    end_kzt_total = c.fetchone()[0] or 0
    conn.close()

    end_usdt = get_global_usdt()

    # Виртуальный обмен остатка KZT в USD по курсу скупки
    from config import buy_rate
    if buy_rate and buy_rate > 0:
        leftover_usd_virtual = end_kzt_total / buy_rate
    else:
        leftover_usd_virtual = 0

    # Итоговый "виртуальный" USDT баланс
    total_usd_virtual = end_usdt + leftover_usd_virtual
    start_usd_virtual = start_usdt + (start_kzt_total / buy_rate if buy_rate and buy_rate > 0 else 0)

    profit_usd = total_usd_virtual - start_usd_virtual

    # --- ИСПРАВЛЕНО: Оборот — сумма всех продаж (пополнений) за время сессии ---
    conn = sqlite3.connect('arbitrage_bot.db')
    c = conn.cursor()
    # Считаем оборот по всем продажам (пополнениям), которые были ЗА ВСЁ ВРЕМЯ
    # Если хочешь только за сессию — можно добавить фильтр по времени
    c.execute('''
        SELECT SUM(final_cost_kzt) FROM deals
        WHERE op_type = 'sell'
    ''')
    total_sales = c.fetchone()[0] or 0
    conn.close()

    turnover_kzt = total_sales

    # Убираем сессию
    del active_sessions[user_id]

    await message.reply(f"""
✅ Сессия завершена.

📊 Отчёт:
• Было: {start_kzt_total:.2f} KZT / {start_usdt:.2f} USDT
• Стало: {end_kzt_total:.2f} KZT / {end_usdt:.2f} USDT
• Виртуальный обмен остатка: {leftover_usd_virtual:.2f} USDT
• Итого вирт. баланс: {total_usd_virtual:.2f} USDT
• Профит за сессию: {profit_usd:.2f} USDT
• Оборот (по всем продажам): {turnover_kzt:.2f} KZT
• Тенге остались на картах.
""")

@router.message(Command("stat"))
async def cmd_stat(message: Message):
    from datetime import date
    today = date.today().strftime("%Y-%m-%d")

    conn = sqlite3.connect('arbitrage_bot.db')
    c = conn.cursor()

    # Объём (все продажи)
    c.execute('''
        SELECT SUM(final_cost_kzt) FROM deals
        WHERE op_type = 'sell' AND date(date_time) = ?
    ''', (today,))
    total_turnover = c.fetchone()[0] or 0

    # Сделки
    c.execute('''
        SELECT COUNT(*) FROM deals
        WHERE date(date_time) = ?
    ''', (today,))
    total_deals = c.fetchone()[0]

    # Профит в KZT: доход - расход
    c.execute('''
        SELECT SUM(final_cost_kzt) FROM deals
        WHERE op_type = 'buy' AND date(date_time) = ?
    ''', (today,))
    total_spent = c.fetchone()[0] or 0

    c.execute('''
        SELECT SUM(final_cost_kzt) FROM deals
        WHERE op_type = 'sell' AND date(date_time) = ?
    ''', (today,))
    total_income = c.fetchone()[0] or 0

    profit_kzt = total_income - total_spent

    conn.close()

    await message.answer(f"""
📊 Статистика за {today}:
• Оборот: {total_turnover:.2f} KZT
• Профит: {profit_kzt:.2f} KZT
• Сделок: {total_deals}
• Закупов: {total_spent:.2f} KZT
• Продаж: {total_income:.2f} KZT
""")

@router.message(Command("chart"))
async def cmd_chart(message: Message):
    from datetime import date, timedelta

    today = date.today()
    days = []
    profits = []

    for i in range(7):
        day = today - timedelta(days=i)
        day_str = day.strftime("%Y-%m-%d")

        conn = sqlite3.connect('arbitrage_bot.db')
        c = conn.cursor()

        c.execute('''
            SELECT SUM(final_cost_kzt) FROM deals
            WHERE op_type = 'buy' AND date(date_time) = ?
        ''', (day_str,))
        total_spent = c.fetchone()[0] or 0

        c.execute('''
            SELECT SUM(final_cost_kzt) FROM deals
            WHERE op_type = 'sell' AND date(date_time) = ?
        ''', (day_str,))
        total_income = c.fetchone()[0] or 0

        profit_kzt = total_income - total_spent

        days.append(day.strftime("%d.%m"))
        profits.append(profit_kzt)

        conn.close()

    # Найдём максимум для шкалы
    max_val = max(abs(x) for x in profits) if profits else 1
    if max_val == 0:
        max_val = 1

    # Генерируем график
    bars = []
    for p in profits:
        bar_len = int((abs(p) / max_val) * 10)
        if p >= 0:
            bar = "█" * bar_len
        else:
            bar = "░" * bar_len
        bars.append(bar)

    chart_lines = []
    for i in range(len(days)):
        chart_lines.append(f"{days[i]} {bars[i]} {profits[i]:.0f}")

    chart_str = "\n".join(reversed(chart_lines))

    await message.answer(f"📈 Профит за 7 дней:\n\n{chart_str}")

@router.message(Command("back"))
async def cmd_back(message: Message):
    user_id = message.from_user.id
    card_name = active_cards.get(user_id)
    if not card_name:
        await message.reply("❌ Выбери активную карту: /use card1")
        return
    last_deal = get_last_deal(card_name)
    if not last_deal:
        await message.reply("❌ Нет сделок для отмены по этой карте.")
        return
    op_type, final_cost_kzt, amount_usd = last_deal
    if op_type == 'buy':
        update_card_balance(card_name, final_cost_kzt, is_sell=True)
        add_global_usdt(-amount_usd)
    elif op_type == 'sell':
        update_card_balance(card_name, final_cost_kzt, is_sell=False)
        add_global_usdt(amount_usd)
    delete_last_deal(card_name)
    await message.reply(f"✅ Последняя сделка отменена. Возвращено: {final_cost_kzt:.2f} KZT и {amount_usd} USD")

@router.message()
async def handle_worker_message(message: Message):
    text = message.text.strip()
    user_name = message.from_user.first_name
    user_id = message.from_user.id
    card_name = active_cards.get(user_id)
    if not card_name:
        await message.reply("❌ Выбери активную карту: /use card1")
        return
    parsed = parse_structured_message(text)
    if parsed:
        op_type, amount_usd, rate_kzt, fee_percent = parsed
        final_cost_kzt = calculate_final_cost_kzt(amount_usd, rate_kzt, fee_percent)
        add_deal(user_id, user_name, card_name, op_type, amount_usd, rate_kzt, fee_percent, final_cost_kzt)
        if op_type == 'buy':
            update_card_balance(card_name, final_cost_kzt, is_sell=False)
            add_global_usdt(amount_usd)
        elif op_type == 'sell':
            update_card_balance(card_name, final_cost_kzt, is_sell=True)
            add_global_usdt(-amount_usd)
            add_turnover_to_card(card_name, final_cost_kzt)

            # Проверяем оборот за день
            daily_turnover = update_daily_turnover(card_name)
            if daily_turnover > 500000:
                await message.reply(f"⚠️ Оборот по карте '{card_name}' превысил 500 000 KZT за сегодня ({daily_turnover:.2f} KZT).")

        action = "доход" if op_type == 'sell' else "затраты"
        await message.reply(f"✅ {message.text.split()[0]}: {amount_usd}$ по курсу {rate_kzt} → {action}: {final_cost_kzt:.2f} KZT")
    else:
        pass