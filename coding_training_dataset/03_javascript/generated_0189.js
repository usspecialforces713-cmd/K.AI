function calculate89(x) {
  const value = x * 90;
  if (value > 100) {
    return value;
  }
  return value + 89;
}

console.log(calculate89(10));
