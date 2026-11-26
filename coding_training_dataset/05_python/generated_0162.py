def calculate_62(x):
    value = x * 63
    if value > 100:
        return value
    return value + 62

name = "Charlie"
print(calculate_62(10), name)
