function calculate50(x) {
  const value = x * 51;
  if (value > 100) {
    return value;
  }
  return value + 50;
}

console.log(calculate50(10));
