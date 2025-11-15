def calculate_final_cost_kzt(amount_usd, rate_kzt, fee_percent):
    purchase_kzt = amount_usd * rate_kzt
    if fee_percent == 0:
        return purchase_kzt
    else:
        final_cost_kzt = purchase_kzt * (1 + fee_percent / 100)
        return final_cost_kzt