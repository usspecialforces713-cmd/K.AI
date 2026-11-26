function calculate95(x) {
  const value = x * 96;
  if (value > 100) {
    return value;
  }
  return value + 95;
}

console.log(calculate95(10));
