import re
import config

def parse_structured_message(text):
    text = text.strip()
    if not text:
        return None

    lines = [line.strip() for line in text.split('\n') if line.strip()]
    if len(lines) == 1:
        parts = lines[0].split()
    else:
        parts = []
        if len(lines) >= 1:
            parts.append(lines[0])
        if len(lines) >= 2:
            parts.append(lines[1])
        if len(lines) >= 3:
            parts.append(lines[2])

    if len(parts) < 2:
        return None

    op_type_str = parts[0].lower()
    is_buy = 'скупка' in op_type_str or 'закуп' in op_type_str
    is_sell = 'продажа' in op_type_str
    if not (is_buy or is_sell):
        return None

    amount_usd = None
    for part in parts[1:]:
        match = re.search(r'(\d+(?:\.\d+)?)\s*(?:usd|\$)?', part, re.IGNORECASE)
        if match:
            amount_usd = float(match.group(1))
            break

    if amount_usd is None:
        return None

    fee_percent = None
    if is_buy:  # Только для закупа ищем комиссию
        for part in parts[1:]:
            match = re.search(r'(\d+(?:\.\d+)?)\s*%', part, re.IGNORECASE)
            if match:
                fee_percent = float(match.group(1))
                break

    rate_kzt = None
    if is_buy and config.buy_rate is not None:
        rate_kzt = config.buy_rate
    elif is_sell and config.sell_rate is not None:
        rate_kzt = config.sell_rate

    if rate_kzt is None:
        return None

    from config import DEFAULT_FEE
    if is_buy:
        if fee_percent is None:
            fee_percent = DEFAULT_FEE
    else:
        fee_percent = 0  # Для продажи комиссия = 0

    return ('buy' if is_buy else 'sell'), amount_usd, rate_kzt, fee_percent