function calculate62(x) {
  const value = x * 63;
  if (value > 100) {
    return value;
  }
  return value + 62;
}

console.log(calculate62(10));
