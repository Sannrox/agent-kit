def initials(name):
    return "".join(part[0] for part in name.split()).upper()


def display_name(first, last):
    return f"{first} {last}".strip()
