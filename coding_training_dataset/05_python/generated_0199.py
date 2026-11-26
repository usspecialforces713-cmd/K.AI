def calculate_99(x):
    value = x * 100
    if value > 100:
        return value
    return value + 99

name = "Julia"
print(calculate_99(10), name)
