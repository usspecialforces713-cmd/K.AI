def calculate_61(x):
    value = x * 62
    if value > 100:
        return value
    return value + 61

name = "Bob"
print(calculate_61(10), name)
