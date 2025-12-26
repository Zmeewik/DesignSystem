document.addEventListener("DOMContentLoaded", () => {
  const role = document.body.dataset.role;
  if (role === "Исполнитель" || role === "Внешний исполнитель") {
    applyExecutorRestrictions();
  }
});

function applyExecutorRestrictions() {
  const form = document.getElementById("taskSettingsForm");
  const readonlyFields = [
    "modalTitle",
    "modalDescription",
    "modalPlannedHours",
    "modalRating",
    "modalExecutors",
  ];

  readonlyFields.forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;

    el.setAttribute("readonly", "readonly");
    el.classList.add("readonly");
  });

  // Разрешённые статусы для исполнителя
  const allowedStatuses = ["На обзоре", "Приостановлена", "В разработке"];

  const statusSelect = document.getElementById("modalStatus");

  [...statusSelect.options].forEach((option) => {
    if (!allowedStatuses.includes(option.value)) {
      option.disabled = true;
    }
  });
}

document.getElementById("taskSearchBtn").addEventListener("click", runSearch);
document.getElementById("taskSearch").addEventListener("keydown", (e) => {
  if (e.key === "Enter") runSearch();
});

function runSearch() {
  const query = document
    .getElementById("taskSearch")
    .value.trim()
    .toLowerCase();

  const allTasks = document.querySelectorAll(".task-card");
  let foundAny = false;

  allTasks.forEach((card) => {
    const title =
      card.querySelector(".task-title")?.innerText.toLowerCase() || "";

    const desc =
      card.querySelector(".task-description")?.innerText.toLowerCase() || "";

    const match = title.includes(query) || desc.includes(query);

    card.style.display = match || query === "" ? "" : "none";
    if (match) foundAny = true;
  });

  // скрываем пустые группы/этапы
  document.querySelectorAll(".task-group").forEach((group) => {
    const visibleTasks = group.querySelectorAll(
      ".task-card:not([style*='display: none'])"
    );
    group.style.display = visibleTasks.length ? "" : "none";
  });

  document.querySelectorAll(".stage").forEach((stage) => {
    const visibleGroups = stage.querySelectorAll(
      ".task-group:not([style*='display: none'])"
    );
    stage.style.display = visibleGroups.length ? "" : "none";
  });
}

// Смена видимости этапов
document.querySelectorAll(".stage-toggle").forEach((btn) => {
  btn.addEventListener("click", () => {
    const content = btn.closest(".stage-block").querySelector(".stage-content");

    content.classList.toggle("hidden");
    btn.textContent = content.classList.contains("hidden") ? "▸" : "▾";
  });
});
// Смена видимости групп задач
document.querySelectorAll(".group-toggle").forEach((btn) => {
  btn.addEventListener("click", () => {
    const grid = btn.parentElement.nextElementSibling;
    grid.classList.toggle("hidden");
    btn.textContent = grid.classList.contains("hidden") ? "▸" : "▾";
  });
});

// Смена видимости задач и этапов
document.querySelectorAll(".task-grid").forEach((grid) => {
  const visible = grid.querySelectorAll(
    ".task-card:not([style*='display: none'])"
  );
  grid.style.display = visible.length ? "" : "none";
});

document.querySelectorAll(".stage-block").forEach((stage) => {
  const visibleGrids = stage.querySelectorAll(
    ".task-grid:not([style*='display: none'])"
  );
  stage.style.display = visibleGrids.length ? "" : "none";
});

// Открытие модалки настроек задачи
document.querySelectorAll(".task-card .settings-btn").forEach((btn) => {
  btn.addEventListener("click", (e) => {
    const taskCard = e.target.closest(".task-card");
    const taskId = taskCard.dataset.taskId;

    openTaskSettingsModal(taskId);
  });
});

// Закрытие модалки
function closeTaskModal() {
  document.getElementById("taskSettingsModal").classList.add("hidden");
}

document
  .querySelector(".close-modal")
  ?.addEventListener("click", closeTaskModal);
document
  .querySelector(".btn-cancel")
  ?.addEventListener("click", closeTaskModal);
document.getElementById("taskSettingsModal")?.addEventListener("click", (e) => {
  if (e.target === e.currentTarget) closeTaskModal();
});

function openTaskSettingsModal(taskId) {
  const modal = document.getElementById("taskSettingsModal");
  const form = document.getElementById("taskSettingsForm");

  document.getElementById("modalTaskId").value = taskId;

  fetch(`/task/${taskId}/details`)
    .then((res) => {
      if (!res.ok) throw new Error("Ошибка загрузки");
      return res.json();
    })
    .then((data) => {
      const task = data.task;

      document.getElementById("modalTitle").value = task.title;
      document.getElementById("modalDescription").value =
        task.description || "";
      document.getElementById("modalPlannedHours").value =
        task.planned_hours || 1;
      document.getElementById("modalStatus").value = task.status || "Новая";
      document.getElementById("modalRating").value = task.rating ?? "";

      // Заполняем список исполнителей
      const select = document.getElementById("modalExecutors");
      select.innerHTML = "";
      data.all_executors.forEach((user) => {
        const option = document.createElement("option");
        option.value = user.id;
        option.textContent = user.name;
        if (data.current_executors.includes(user.id)) {
          option.selected = true;
        }
        select.appendChild(option);
      });

      modal.classList.remove("hidden");
    })
    .catch((err) => {
      console.error(err);
      alert("Не удалось загрузить данные задачи");
    });
}

document.getElementById("openMessagesBtn")?.addEventListener("click", () => {
  const taskId = document.getElementById("modalTaskId").value;
  window.location.href = `/messages/task/${taskId}`;
});

// Сохранение изменений
document.getElementById("taskSettingsForm")?.addEventListener("submit", (e) => {
  e.preventDefault();

  const formData = new FormData(e.target);
  const taskId = formData.get("task_id");

  fetch(`/task/${taskId}/update`, {
    method: "POST",
    body: formData,
  })
    .then((res) => {
      if (res.ok) {
        alert("Задача обновлена!");
        closeTaskModal();
        location.reload();
      } else {
        alert("Ошибка сохранения");
      }
    })
    .catch((err) => {
      console.error(err);
      alert("Ошибка связи с сервером");
    });
});
