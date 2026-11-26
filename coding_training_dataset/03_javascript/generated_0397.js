function calculate97(x) {
  const value = x * 98;
  if (value > 100) {
    return value;
  }
  return value + 97;
}

console.log(calculate97(10));
