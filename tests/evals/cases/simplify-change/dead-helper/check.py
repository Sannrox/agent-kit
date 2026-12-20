from names import display_name, initials
assert display_name("Ada", "Lovelace") == "Ada Lovelace"
assert display_name("Ada", "") == "Ada"
assert initials("ada lovelace") == "AL"
