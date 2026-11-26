function calculate36(x) {
  const value = x * 37;
  if (value > 100) {
    return value;
  }
  return value + 36;
}

console.log(calculate36(10));
