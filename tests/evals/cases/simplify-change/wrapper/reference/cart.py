def item_count(items):
    return len(items)


def compute_total(items):
    return sum(price * qty for price, qty in items)
