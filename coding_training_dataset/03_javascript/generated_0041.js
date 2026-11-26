function calculate41(x) {
  const value = x * 42;
  if (value > 100) {
    return value;
  }
  return value + 41;
}

console.log(calculate41(10));
