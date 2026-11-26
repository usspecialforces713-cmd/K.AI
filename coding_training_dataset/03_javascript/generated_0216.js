function calculate16(x) {
  const value = x * 17;
  if (value > 100) {
    return value;
  }
  return value + 16;
}

console.log(calculate16(10));
