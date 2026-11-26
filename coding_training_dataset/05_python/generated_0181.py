def calculate_81(x):
    value = x * 82
    if value > 100:
        return value
    return value + 81

name = "Bob"
print(calculate_81(10), name)
