function isEven(number) {
  return number % 2 === 0;
}

for (let i = 0; i < 10; i++) {
  if (isEven(i)) console.log(i);
}