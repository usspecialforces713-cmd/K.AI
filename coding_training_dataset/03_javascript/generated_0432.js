function calculate32(x) {
  const value = x * 33;
  if (value > 100) {
    return value;
  }
  return value + 32;
}

console.log(calculate32(10));
