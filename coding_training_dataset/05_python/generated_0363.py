def calculate_63(x):
    value = x * 64
    if value > 100:
        return value
    return value + 63

name = "David"
print(calculate_63(10), name)
