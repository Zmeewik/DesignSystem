// Конфигурация таблицы
const tableConfig = {
  name: "roles",
  permissions: {
    administrator: "edit",
  },
  fields: [
    { key: "id", label: "ID", type: "text", readonly: true },
    { key: "name", label: "Название", type: "text", limit: 100 },
    { key: "description", label: "Описание", type: "text", limit: 300 },
    {
      key: "default_route",
      label: "Маршрут по умолчанию",
      type: "text",
      limit: 100,
    },
    {
      key: "access_level",
      label: "Уровень доступа",
      type: "select",
      options: [
        "Менеджер",
        "Бухгалтер",
        "Исполнитель",
        "Внешний исполнитель",
        "Клиент",
        "Руководитель",
        "Аналитик",
        "Отдел кадров",
        "Администратор",
        "Юрист",
      ],
    },
  ],
};

let currentItem = null;

// Рендеринг списка ролей
function renderList(items) {
  const list = document.getElementById("itemsList");
  if (!list) return;

  list.innerHTML = "";

  items.forEach((item) => {
    const div = document.createElement("div");
    div.className = "table-item";
    div.dataset.id = item.id;

    div.innerHTML = `
      <div class="item-name">#${item.id} - ${item.name}</div>
      <div class="item-desc">${item.description || "Без описания"}</div>
    `;

    div.addEventListener("click", () => selectItem(item, div));
    list.appendChild(div);
  });
}

// Выбор роли
function selectItem(item, element) {
  currentItem = item;

  // Активный класс
  document
    .querySelectorAll(".table-item")
    .forEach((el) => el.classList.remove("active"));
  element.classList.add("active");

  document.getElementById("detailsTitle").textContent = `Роль: ${item.name}`;

  const form = document.getElementById("detailsForm");
  form.innerHTML = "";
  form.classList.remove("hidden");

  tableConfig.fields.forEach((field) => {
    const group = document.createElement("div");
    group.className = "form-group";

    const label = document.createElement("label");
    label.textContent = field.label;

    let input;
    if (field.type === "select") {
      input = document.createElement("select");
      field.options.forEach((opt) => {
        const o = document.createElement("option");
        o.value = opt;
        o.textContent = opt;
        if (opt === item[field.key]) o.selected = true;
        input.appendChild(o);
      });
    } else {
      input = document.createElement("input");
      input.type = field.type || "text";
      input.value = item[field.key] || "";
    }

    input.name = field.key;
    input.disabled = field.readonly;

    group.appendChild(label);
    group.appendChild(input);
    form.appendChild(group);
  });
}

// Поиск
document.getElementById("taskSearch")?.addEventListener("input", (e) => {
  const query = e.target.value.toLowerCase().trim();
  const filtered = window.initialRoles.filter(
    (role) =>
      role.name.toLowerCase().includes(query) ||
      (role.description || "").toLowerCase().includes(query)
  );
  renderList(filtered);
});

// Добавление новой роли
document.getElementById("addBtn")?.addEventListener("click", () => {
  const newRole = {
    id: "new",
    name: "Новая роль",
    description: "",
    default_route: "",
    access_level: "",
  };
  // Создаём временный элемент для active
  const tempDiv = document.createElement("div");
  selectItem(newRole, tempDiv);
  document.getElementById("detailsTitle").textContent = "Новая роль";
});

// Сохранение
document.getElementById("saveBtn")?.addEventListener("click", async () => {
  if (!currentItem) return alert("Выберите или создайте роль");

  const data = { id: currentItem.id };
  document
    .querySelectorAll("#detailsForm input, #detailsForm select")
    .forEach((input) => {
      data[input.name] = input.value.trim();
    });

  const payload = {
    insert: currentItem.id === "new" ? [data] : [],
    update: currentItem.id !== "new" ? [{ ...data, id: currentItem.id }] : [],
    delete: [],
  };

  try {
    const res = await fetch("/admin/table/roles/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (res.ok) {
      alert("Сохранено!");
      location.reload();
    } else {
      const errorText = await res.text();
      alert(`Ошибка: ${errorText}`);
    }
  } catch (err) {
    console.error(err);
    alert("Ошибка связи с сервером");
  }
});

// Удаление
document.getElementById("deleteBtn")?.addEventListener("click", async () => {
  if (!currentItem || currentItem.id === "new") {
    return alert("Выберите существующую роль для удаления");
  }

  if (!confirm(`Удалить роль "${currentItem.name}"?`)) return;

  const payload = {
    insert: [],
    update: [],
    delete: [{ id: currentItem.id }],
  };

  try {
    const res = await fetch("/admin/table/roles/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (res.ok) {
      alert("Роль удалена");
      location.reload();
    } else {
      const errorText = await res.text();
      alert(`Ошибка: ${errorText}`);
    }
  } catch (err) {
    console.error(err);
    alert("Ошибка связи");
  }
});

// Инициализация списка при загрузке
if (window.initialRoles && window.initialRoles.length > 0) {
  renderList(window.initialRoles);
} else {
  console.warn("initialRoles не найдены");
}
