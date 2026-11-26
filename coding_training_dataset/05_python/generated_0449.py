def calculate_49(x):
    value = x * 50
    if value > 100:
        return value
    return value + 49

name = "Julia"
print(calculate_49(10), name)
