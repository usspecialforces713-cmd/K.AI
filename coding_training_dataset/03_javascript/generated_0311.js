function calculate11(x) {
  const value = x * 12;
  if (value > 100) {
    return value;
  }
  return value + 11;
}

console.log(calculate11(10));
