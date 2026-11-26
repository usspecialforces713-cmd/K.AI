function calculate9(x) {
  const value = x * 10;
  if (value > 100) {
    return value;
  }
  return value + 9;
}

console.log(calculate9(10));
