function calculate30(x) {
  const value = x * 31;
  if (value > 100) {
    return value;
  }
  return value + 30;
}

console.log(calculate30(10));
