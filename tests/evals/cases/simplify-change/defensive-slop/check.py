from config import parse_pairs
assert parse_pairs("a = 1\nb=2\n") == {"a": "1", "b": "2"}
assert parse_pairs("# comment\na=1") == {"a": "1"}
assert parse_pairs("k=v=w") == {"k": "v=w"}
assert parse_pairs("") == {}
