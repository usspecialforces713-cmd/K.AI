function calculate80(x) {
  const value = x * 81;
  if (value > 100) {
    return value;
  }
  return value + 80;
}

console.log(calculate80(10));
