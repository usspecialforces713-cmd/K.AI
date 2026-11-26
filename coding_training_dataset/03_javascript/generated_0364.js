function calculate64(x) {
  const value = x * 65;
  if (value > 100) {
    return value;
  }
  return value + 64;
}

console.log(calculate64(10));
