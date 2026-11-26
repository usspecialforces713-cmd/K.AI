function calculate52(x) {
  const value = x * 53;
  if (value > 100) {
    return value;
  }
  return value + 52;
}

console.log(calculate52(10));
