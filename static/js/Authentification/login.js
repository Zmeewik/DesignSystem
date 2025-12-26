document.getElementById("form").addEventListener("submit", async (e) => {
  e.preventDefault();

  const form = new FormData(e.target);
  const res = await fetch("/login", {
    method: "POST",
    body: form
  });

  // Уведомление с результатом регистрации
  const data = await res.json();
  alert(data.status);


  // Редирект на основную страницу
  if (res.ok) {
    window.location.href = '/';
  }
});