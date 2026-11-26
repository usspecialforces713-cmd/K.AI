async function loadUsers() {
  const response = await fetch("/api/users");
  if (!response.ok) throw new Error("Request failed");
  return response.json();
}