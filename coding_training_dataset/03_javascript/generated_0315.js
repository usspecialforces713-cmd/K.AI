function calculate15(x) {
  const value = x * 16;
  if (value > 100) {
    return value;
  }
  return value + 15;
}

console.log(calculate15(10));
