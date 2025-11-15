import sqlite3
from datetime import datetime
from config import DB_NAME

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS deals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            worker_id INTEGER,
            worker_name TEXT,
            card_name TEXT,
            op_type TEXT,  -- 'buy' или 'sell'
            amount_usd REAL,
            rate_kzt REAL,
            purchase_kzt REAL,
            fee_percent REAL,
            final_cost_kzt REAL,
            date_time TEXT
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS cards (
            id INTEGER PRIMARY KEY,
            card_name TEXT UNIQUE,
            balance_kzt REAL DEFAULT 0,
            total_turnover_kzt REAL DEFAULT 0
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS global_crypto (
            id INTEGER PRIMARY KEY,
            total_usdt REAL DEFAULT 0
        )
    ''')
    # НОВАЯ ТАБЛИЦА
    c.execute('''
        CREATE TABLE IF NOT EXISTS daily_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            card_name TEXT,
            date TEXT,
            total_turnover_kzt REAL,
            total_profit_kzt REAL,
            total_deals INTEGER
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            card_name TEXT,
            start_kzt REAL,
            start_usdt REAL,
            start_time TEXT,
            end_kzt REAL,
            end_usdt REAL,
            end_time TEXT,
            profit_kzt REAL,
            profit_usd REAL,
            turnover_kzt REAL
        )
    ''')
    # Инициализируем начальный баланс, если таблица пуста
    c.execute('INSERT OR IGNORE INTO global_crypto (id, total_usdt) VALUES (1, 0)')
    conn.commit()
    conn.close()

def add_card(card_name):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute('INSERT INTO cards (card_name) VALUES (?)', (card_name,))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        conn.close()
        return False  # Карта с таким именем уже есть

def delete_card(card_name):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        # Проверяем, есть ли карта и пустой ли баланс
        c.execute('SELECT balance_kzt FROM cards WHERE card_name = ?', (card_name,))
        result = c.fetchone()
        if not result:
            conn.close()
            return False, "❌ Карта не найдена."
        
        balance = result[0]
        if balance != 0:
            conn.close()
            return False, "❌ Нельзя удалить карту с ненулевым балансом."

        # Удаляем карту
        c.execute('DELETE FROM cards WHERE card_name = ?', (card_name,))
        conn.commit()
        conn.close()
        return True, "✅ Карта удалена."
    except Exception as e:
        conn.close()
        return False, f"❌ Ошибка: {e}"

def get_all_cards():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('SELECT card_name, balance_kzt, total_turnover_kzt FROM cards')
    result = c.fetchall()
    conn.close()
    return result

def get_card_by_name(card_name):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('SELECT balance_kzt FROM cards WHERE card_name = ?', (card_name,))
    result = c.fetchone()
    conn.close()
    return result

def update_card_balance(card_name, amount_kzt, is_sell=False):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    if is_sell:
        c.execute('''
            UPDATE cards
            SET balance_kzt = balance_kzt + ?
            WHERE card_name = ?
        ''', (amount_kzt, card_name))
    else:
        c.execute('''
            UPDATE cards
            SET balance_kzt = balance_kzt - ?
            WHERE card_name = ?
        ''', (amount_kzt, card_name))
    conn.commit()
    conn.close()

def set_card_balance_kzt(card_name, amount_kzt):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('UPDATE cards SET balance_kzt = ? WHERE card_name = ?', (amount_kzt, card_name))
    conn.commit()
    conn.close()

def add_card_balance_kzt(card_name, amount_kzt):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('UPDATE cards SET balance_kzt = balance_kzt + ? WHERE card_name = ?', (amount_kzt, card_name))
    conn.commit()
    conn.close()

def get_global_usdt():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('SELECT total_usdt FROM global_crypto WHERE id = 1')
    result = c.fetchone()
    conn.close()
    return result[0] if result else 0

def set_global_usdt(amount):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('UPDATE global_crypto SET total_usdt = ? WHERE id = 1', (amount,))
    conn.commit()
    conn.close()

def add_global_usdt(amount):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('UPDATE global_crypto SET total_usdt = total_usdt + ? WHERE id = 1', (amount,))
    conn.commit()
    conn.close()

def add_deal(worker_id, worker_name, card_name, op_type, amount_usd, rate_kzt, fee_percent, final_cost_kzt):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    date_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    purchase_kzt = amount_usd * rate_kzt
    c.execute('''
        INSERT INTO deals (worker_id, worker_name, card_name, op_type, amount_usd, rate_kzt, purchase_kzt, fee_percent, final_cost_kzt, date_time)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (worker_id, worker_name, card_name, op_type, amount_usd, rate_kzt, purchase_kzt, fee_percent, final_cost_kzt, date_time))
    conn.commit()
    conn.close()

def get_last_deal(card_name):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        SELECT op_type, final_cost_kzt, amount_usd FROM deals WHERE card_name = ? ORDER BY id DESC LIMIT 1
    ''', (card_name,))
    result = c.fetchone()
    conn.close()
    return result

def delete_last_deal(card_name):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        DELETE FROM deals WHERE id = (SELECT id FROM deals WHERE card_name = ? ORDER BY id DESC LIMIT 1)
    ''', (card_name,))
    conn.commit()
    conn.close()

def add_turnover_to_card(card_name, amount_kzt):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        UPDATE cards
        SET total_turnover_kzt = total_turnover_kzt + ?
        WHERE card_name = ?
    ''', (amount_kzt, card_name))
    conn.commit()
    conn.close()

def create_session(card_name, start_kzt, start_usdt):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute('''
        INSERT INTO sessions (card_name, start_kzt, start_usdt, start_time)
        VALUES (?, ?, ?, ?)
    ''', (card_name, start_kzt, start_usdt, start_time))
    conn.commit()
    conn.close()

def close_session(card_name, end_kzt, end_usdt, profit_kzt, profit_usd, turnover_kzt):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    end_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute('''
        UPDATE sessions
        SET end_kzt = ?, end_usdt = ?, end_time = ?, profit_kzt = ?, profit_usd = ?, turnover_kzt = ?
        WHERE card_name = ? AND end_time IS NULL
    ''', (end_kzt, end_usdt, end_time, profit_kzt, profit_usd, turnover_kzt, card_name))
    conn.commit()
    conn.close()

def get_active_session(card_name):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        SELECT start_kzt, start_usdt, start_time FROM sessions
        WHERE card_name = ? AND end_time IS NULL
    ''', (card_name,))
    result = c.fetchone()
    conn.close()
    return result

def update_daily_turnover(card_name):
    from datetime import date
    today = date.today().strftime("%Y-%m-%d")

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    # Суммируем все продажи за сегодня по карте
    c.execute('''
        SELECT SUM(final_cost_kzt) FROM deals
        WHERE card_name = ? AND op_type = 'sell' AND date(date_time) = ?
    ''', (card_name, today))
    total_turnover = c.fetchone()[0] or 0

    # Проверяем, есть ли уже запись за сегодня
    c.execute('''
        SELECT id FROM daily_stats WHERE card_name = ? AND date = ?
    ''', (card_name, today))
    exists = c.fetchone()

    if exists:
        c.execute('''
            UPDATE daily_stats
            SET total_turnover_kzt = ?
            WHERE card_name = ? AND date = ?
        ''', (total_turnover, card_name, today))
    else:
        c.execute('''
            INSERT INTO daily_stats (card_name, date, total_turnover_kzt, total_profit_kzt, total_deals)
            VALUES (?, ?, ?, 0, 0)
        ''', (card_name, today, total_turnover))

    conn.commit()
    conn.close()

    return total_turnover