def calculate_30(x):
    value = x * 31
    if value > 100:
        return value
    return value + 30

name = "Alice"
print(calculate_30(10), name)
