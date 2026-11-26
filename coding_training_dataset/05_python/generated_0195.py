def calculate_95(x):
    value = x * 96
    if value > 100:
        return value
    return value + 95

name = "Fatima"
print(calculate_95(10), name)
