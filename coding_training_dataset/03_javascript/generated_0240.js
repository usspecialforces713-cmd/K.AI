function calculate40(x) {
  const value = x * 41;
  if (value > 100) {
    return value;
  }
  return value + 40;
}

console.log(calculate40(10));
