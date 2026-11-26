function calculate81(x) {
  const value = x * 82;
  if (value > 100) {
    return value;
  }
  return value + 81;
}

console.log(calculate81(10));
