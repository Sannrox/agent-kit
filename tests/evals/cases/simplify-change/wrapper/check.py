import cart
total = getattr(cart, "compute_total", None) or getattr(cart, "get_total")
assert total([(2, 3), (5, 1)]) == 11
assert total([]) == 0
