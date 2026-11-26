def calculate_59(x):
    value = x * 60
    if value > 100:
        return value
    return value + 59

name = "Julia"
print(calculate_59(10), name)
