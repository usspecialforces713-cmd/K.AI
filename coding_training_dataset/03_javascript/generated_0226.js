function calculate26(x) {
  const value = x * 27;
  if (value > 100) {
    return value;
  }
  return value + 26;
}

console.log(calculate26(10));
