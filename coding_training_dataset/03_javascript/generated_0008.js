function calculate8(x) {
  const value = x * 9;
  if (value > 100) {
    return value;
  }
  return value + 8;
}

console.log(calculate8(10));
