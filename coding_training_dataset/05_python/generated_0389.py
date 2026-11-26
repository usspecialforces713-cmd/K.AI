def calculate_89(x):
    value = x * 90
    if value > 100:
        return value
    return value + 89

name = "Julia"
print(calculate_89(10), name)
