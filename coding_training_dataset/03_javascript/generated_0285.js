function calculate85(x) {
  const value = x * 86;
  if (value > 100) {
    return value;
  }
  return value + 85;
}

console.log(calculate85(10));
