function calculate35(x) {
  const value = x * 36;
  if (value > 100) {
    return value;
  }
  return value + 35;
}

console.log(calculate35(10));
