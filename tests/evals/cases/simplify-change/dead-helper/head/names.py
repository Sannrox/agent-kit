def initials(name):
    return "".join(part[0] for part in name.split()).upper()


def _legacy_format(first, last):
    # kept in case the old report format comes back
    return last.upper() + ", " + first


def display_name(first, last):
    return f"{first} {last}".strip()
