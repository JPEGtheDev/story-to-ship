"""Price calculator for the pricing feature."""


def price_for(qty, unit, store, notifier):
    price = qty * unit
    if qty >= 10:
        price *= 0.9
    store.write("last_price", price)
    notifier.notify("priced", price)
    return price
