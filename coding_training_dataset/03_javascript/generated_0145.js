function calculate45(x) {
  const value = x * 46;
  if (value > 100) {
    return value;
  }
  return value + 45;
}

console.log(calculate45(10));
