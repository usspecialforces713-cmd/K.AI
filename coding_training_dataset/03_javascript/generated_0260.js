function calculate60(x) {
  const value = x * 61;
  if (value > 100) {
    return value;
  }
  return value + 60;
}

console.log(calculate60(10));
