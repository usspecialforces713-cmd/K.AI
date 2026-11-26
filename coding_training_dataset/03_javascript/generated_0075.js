function calculate75(x) {
  const value = x * 76;
  if (value > 100) {
    return value;
  }
  return value + 75;
}

console.log(calculate75(10));
