function calculate42(x) {
  const value = x * 43;
  if (value > 100) {
    return value;
  }
  return value + 42;
}

console.log(calculate42(10));
