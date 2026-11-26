function calculate12(x) {
  const value = x * 13;
  if (value > 100) {
    return value;
  }
  return value + 12;
}

console.log(calculate12(10));
