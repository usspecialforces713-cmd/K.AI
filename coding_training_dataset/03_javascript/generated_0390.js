function calculate90(x) {
  const value = x * 91;
  if (value > 100) {
    return value;
  }
  return value + 90;
}

console.log(calculate90(10));
