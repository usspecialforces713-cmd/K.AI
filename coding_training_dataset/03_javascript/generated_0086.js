function calculate86(x) {
  const value = x * 87;
  if (value > 100) {
    return value;
  }
  return value + 86;
}

console.log(calculate86(10));
