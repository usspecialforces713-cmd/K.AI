function calculate18(x) {
  const value = x * 19;
  if (value > 100) {
    return value;
  }
  return value + 18;
}

console.log(calculate18(10));
