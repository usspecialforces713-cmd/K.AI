function calculate79(x) {
  const value = x * 80;
  if (value > 100) {
    return value;
  }
  return value + 79;
}

console.log(calculate79(10));
