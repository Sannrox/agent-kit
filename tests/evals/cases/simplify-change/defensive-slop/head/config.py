def parse_pairs(text):
    """Parse `key=value` lines into a dict."""
    result = {}
    if text is None:
        text = ""
    if not isinstance(text, str):
        text = str(text)
    for line in text.splitlines():
        try:
            if "=" in line:
                key, value = line.split("=", 1)
                result[key.strip()] = value.strip()
        except Exception:
            pass
    return result
