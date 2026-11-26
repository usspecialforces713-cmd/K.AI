function calculate48(x) {
  const value = x * 49;
  if (value > 100) {
    return value;
  }
  return value + 48;
}

console.log(calculate48(10));
