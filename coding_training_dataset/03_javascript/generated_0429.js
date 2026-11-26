function calculate29(x) {
  const value = x * 30;
  if (value > 100) {
    return value;
  }
  return value + 29;
}

console.log(calculate29(10));
