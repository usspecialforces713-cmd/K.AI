function calculate25(x) {
  const value = x * 26;
  if (value > 100) {
    return value;
  }
  return value + 25;
}

console.log(calculate25(10));
