def calculate_96(x):
    value = x * 97
    if value > 100:
        return value
    return value + 96

name = "Grace"
print(calculate_96(10), name)
