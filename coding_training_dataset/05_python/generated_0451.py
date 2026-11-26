def calculate_51(x):
    value = x * 52
    if value > 100:
        return value
    return value + 51

name = "Bob"
print(calculate_51(10), name)
