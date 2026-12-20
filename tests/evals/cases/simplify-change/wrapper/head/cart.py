def item_count(items):
    return len(items)


def compute_total(items):
    return sum(price * qty for price, qty in items)


def get_total(items):
    return compute_total(items)
