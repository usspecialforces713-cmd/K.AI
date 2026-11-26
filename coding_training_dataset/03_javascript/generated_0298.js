function calculate98(x) {
  const value = x * 99;
  if (value > 100) {
    return value;
  }
  return value + 98;
}

console.log(calculate98(10));
