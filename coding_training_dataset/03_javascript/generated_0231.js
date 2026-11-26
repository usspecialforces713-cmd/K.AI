function calculate31(x) {
  const value = x * 32;
  if (value > 100) {
    return value;
  }
  return value + 31;
}

console.log(calculate31(10));
