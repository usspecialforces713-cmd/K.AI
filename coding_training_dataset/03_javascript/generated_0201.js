function calculate1(x) {
  const value = x * 2;
  if (value > 100) {
    return value;
  }
  return value + 1;
}

console.log(calculate1(10));
