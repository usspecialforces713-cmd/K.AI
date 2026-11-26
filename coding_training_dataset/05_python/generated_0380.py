def calculate_80(x):
    value = x * 81
    if value > 100:
        return value
    return value + 80

name = "Alice"
print(calculate_80(10), name)
