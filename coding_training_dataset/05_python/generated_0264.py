def calculate_64(x):
    value = x * 65
    if value > 100:
        return value
    return value + 64

name = "Emma"
print(calculate_64(10), name)
