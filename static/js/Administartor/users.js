// Конфигурация таблицы
const tableConfig = {
  name: "users",
  permissions: {
    administrator: "edit",
  },
  fields: [
    { key: "id", label: "ID", type: "text", readonly: true },
    {
      key: "first_name",
      label: "Имя",
      type: "text",
      limit: 100,
      readonly: true,
    },
    {
      key: "last_name",
      label: "Фамилия",
      type: "text",
      limit: 100,
      readonly: true,
    },
    {
      key: "middle_name",
      label: "Отчество",
      type: "text",
      limit: 100,
      readonly: true,
    },
    { key: "email", label: "Email", type: "text", limit: 200, readonly: true },
    { key: "phone", label: "Телефон", type: "text", limit: 20, readonly: true },
    {
      key: "country",
      label: "Страна",
      type: "text",
      limit: 100,
      readonly: true,
    },
    { key: "birth_date", label: "Дата рождения", type: "date", readonly: true },
    { key: "email_confirmed", label: "Email подтверждён", type: "checkbox" },
    {
      key: "account_status",
      label: "Статус",
      type: "select",
      options: ["active", "inactive", "blocked", "deleted"],
    },
    { key: "roles", label: "Роли", type: "multiselect", options: [] },
  ],
};

let currentItem = null;
let allRoles = [];

// Рендеринг списка пользователей
function renderList(items) {
  const list = document.getElementById("itemsList");
  if (!list) return;

  list.innerHTML = items.length
    ? ""
    : "<div class='item-desc'>Нет пользователей</div>";

  items.forEach((item) => {
    const div = document.createElement("div");
    div.className = "table-item";
    div.dataset.id = item.id;

    div.innerHTML = `
      <div class="item-name">#${item.id} - ${item.first_name || ""} ${
      item.last_name || ""
    }</div>
      <div class="item-desc">${item.email || "Без email"}</div>
    `;

    div.addEventListener("click", () => selectItem(item, div));
    list.appendChild(div);
  });
}

// Выбор пользователя
function selectItem(item, element) {
  currentItem = item;

  document
    .querySelectorAll(".table-item")
    .forEach((el) => el.classList.remove("active"));
  element.classList.add("active");

  document.getElementById("detailsTitle").textContent = `Пользователь: ${
    item.first_name || ""
  } ${item.last_name || ""}`;

  const form = document.getElementById("detailsForm");
  form.innerHTML = "";
  form.classList.remove("hidden");

  tableConfig.fields.forEach((field) => {
    const group = document.createElement("div");
    group.className = "form-group";

    const label = document.createElement("label");
    label.textContent = field.label;

    let input;
    if (field.type === "multiselect") {
      input = document.createElement("select");
      input.multiple = true;
      input.size = 6;
      (window.allRoles || []).forEach((role) => {
        const o = document.createElement("option");
        o.value = role;
        o.textContent = role;
        if (item.roles && item.roles.includes(role)) o.selected = true;
        input.appendChild(o);
      });
    } else if (field.type === "checkbox") {
      input = document.createElement("input");
      input.type = "checkbox";
      input.checked = !!item[field.key];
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
document.getElementById("searchInput")?.addEventListener("input", (e) => {
  const query = e.target.value.toLowerCase().trim();
  const filtered = window.initialUsers.filter(
    (user) =>
      `${user.first_name || ""} ${user.last_name || ""}`
        .toLowerCase()
        .includes(query) || (user.email || "").toLowerCase().includes(query)
  );
  renderList(filtered);
});

// Добавление нового пользователя
document.getElementById("addBtn")?.addEventListener("click", () => {
  const newUser = {
    id: "new",
    first_name: "",
    last_name: "",
    middle_name: "",
    email: "",
    phone: "",
    country: "",
    birth_date: "",
    email_confirmed: false,
    account_status: "active",
    roles: [],
  };
  const tempDiv = document.createElement("div");
  selectItem(newUser, tempDiv);
});

// Сохранение
document.getElementById("saveBtn")?.addEventListener("click", async () => {
  if (!currentItem) return alert("Выберите или создайте пользователя");

  const data = {};
  document
    .querySelectorAll("#detailsForm input, #detailsForm select")
    .forEach((input) => {
      if (input.type === "checkbox") data[input.name] = input.checked;
      else if (input.multiple)
        data[input.name] = Array.from(input.selectedOptions).map(
          (opt) => opt.value
        );
      else data[input.name] = input.value.trim();
    });

  // Если новый убираем id
  if (currentItem.id === "new") {
    delete data.id;
  }

  try {
    const res = await fetch("/admin/users/update", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        user_id: currentItem.id === "new" ? null : currentItem.id,
        ...data,
      }),
    });

    if (res.ok) {
      alert(
        currentItem.id === "new"
          ? "Пользователь создан!"
          : "Изменения сохранены!"
      );
      location.reload();
    } else {
      alert("Ошибка: " + (await res.text()));
    }
  } catch (err) {
    alert("Ошибка связи с сервером");
  }
});

// Удаление
document.getElementById("deleteBtn")?.addEventListener("click", async () => {
  if (!currentItem) return alert("Выберите пользователя");

  if (
    !confirm(
      `Заблокировать/удалить ${currentItem.first_name || ""} ${
        currentItem.last_name || ""
      }?`
    )
  )
    return;

  try {
    const res = await fetch("/admin/users/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: currentItem.id }),
    });

    if (res.ok) {
      alert("Пользователь заблокирован/удалён");
      location.reload();
    } else {
      alert("Ошибка удаления");
    }
  } catch (err) {
    alert("Ошибка связи");
  }
});

// Инициализация
if (window.initialUsers) {
  renderList(window.initialUsers);
}
