function calculate96(x) {
  const value = x * 97;
  if (value > 100) {
    return value;
  }
  return value + 96;
}

console.log(calculate96(10));
