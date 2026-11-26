function calculate51(x) {
  const value = x * 52;
  if (value > 100) {
    return value;
  }
  return value + 51;
}

console.log(calculate51(10));
