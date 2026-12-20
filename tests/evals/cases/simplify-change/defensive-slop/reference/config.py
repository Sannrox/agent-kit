def parse_pairs(text):
    """Parse `key=value` lines into a dict; lines without `=` are skipped."""
    result = {}
    for line in text.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            result[key.strip()] = value.strip()
    return result
