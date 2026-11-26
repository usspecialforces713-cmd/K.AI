def calculate_52(x):
    value = x * 53
    if value > 100:
        return value
    return value + 52

name = "Charlie"
print(calculate_52(10), name)
