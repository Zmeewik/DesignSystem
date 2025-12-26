const logoutBtn = document.querySelector(".logout-btn");
if (logoutBtn) {
  logoutBtn.addEventListener("click", async () => {
    await fetch("/logout", { method: "POST" });
    location.reload();
  });
}

async function loadUserMenu() {
  try {
    const res = await fetch("/api/nav/menu");
    if (!res.ok) throw new Error("Не удалось загрузить меню");

    const { menu } = await res.json();

    const navRight = document.querySelector(".nav-left");
    const dropMenu = document.getElementById("drop-menu");

    // Очищаем старое меню
    dropMenu.innerHTML = "";

    // Добавляем пункты меню
    menu.forEach((item) => {
      const link = document.createElement("a");
      link.href = item.path;
      link.textContent = item.title;
      link.className = "menu-item";
      dropMenu.appendChild(link);
    });
  } catch (err) {
    console.error("Ошибка загрузки меню:", err);
  }
}

// Загружаем меню при загрузке страницы
document.addEventListener("DOMContentLoaded", loadUserMenu);

// Если роль сменилась
window.addEventListener("roleChanged", loadUserMenu);
