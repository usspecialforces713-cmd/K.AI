function calculate10(x) {
  const value = x * 11;
  if (value > 100) {
    return value;
  }
  return value + 10;
}

console.log(calculate10(10));
