function calculate49(x) {
  const value = x * 50;
  if (value > 100) {
    return value;
  }
  return value + 49;
}

console.log(calculate49(10));
