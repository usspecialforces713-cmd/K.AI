def calculate_79(x):
    value = x * 80
    if value > 100:
        return value
    return value + 79

name = "Julia"
print(calculate_79(10), name)
