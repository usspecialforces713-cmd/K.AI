function calculate24(x) {
  const value = x * 25;
  if (value > 100) {
    return value;
  }
  return value + 24;
}

console.log(calculate24(10));
