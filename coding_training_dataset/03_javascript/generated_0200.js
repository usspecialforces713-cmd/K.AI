function calculate0(x) {
  const value = x * 1;
  if (value > 100) {
    return value;
  }
  return value + 0;
}

console.log(calculate0(10));
