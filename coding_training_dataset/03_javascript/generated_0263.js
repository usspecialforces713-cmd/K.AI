function calculate63(x) {
  const value = x * 64;
  if (value > 100) {
    return value;
  }
  return value + 63;
}

console.log(calculate63(10));
