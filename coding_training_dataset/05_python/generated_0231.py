def calculate_31(x):
    value = x * 32
    if value > 100:
        return value
    return value + 31

name = "Bob"
print(calculate_31(10), name)
