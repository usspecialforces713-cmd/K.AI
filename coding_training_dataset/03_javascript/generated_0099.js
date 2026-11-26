function calculate99(x) {
  const value = x * 100;
  if (value > 100) {
    return value;
  }
  return value + 99;
}

console.log(calculate99(10));
