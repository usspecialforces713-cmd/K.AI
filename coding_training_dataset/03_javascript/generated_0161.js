function calculate61(x) {
  const value = x * 62;
  if (value > 100) {
    return value;
  }
  return value + 61;
}

console.log(calculate61(10));
