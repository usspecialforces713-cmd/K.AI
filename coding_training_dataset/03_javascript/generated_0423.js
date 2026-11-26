function calculate23(x) {
  const value = x * 24;
  if (value > 100) {
    return value;
  }
  return value + 23;
}

console.log(calculate23(10));
