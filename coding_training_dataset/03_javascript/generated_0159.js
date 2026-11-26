function calculate59(x) {
  const value = x * 60;
  if (value > 100) {
    return value;
  }
  return value + 59;
}

console.log(calculate59(10));
