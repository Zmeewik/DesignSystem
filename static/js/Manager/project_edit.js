document.addEventListener("DOMContentLoaded", () => {
  const stagesContainer = document.getElementById("stages-container");
  let nextTempStageId = -1;
  let nextTempTaskId = -1;

  // Cписок ролей и исполнителей с сервера
  const mainEl = document.querySelector("main.content");
  const executorRoles = JSON.parse(mainEl.dataset.executorRoles);
  const allExecutors = JSON.parse(mainEl.dataset.executors);
  const projectId = mainEl.dataset.projectId;
  const originalData = JSON.parse(mainEl.dataset.originalProject);

  // Добавление этапа
  function addStage(stage) {
    const stageCard = document.createElement("div");
    stageCard.className = "stage-card";
    stageCard.dataset.stageId = stage?.id ?? nextTempStageId--;
    stageCard.dataset.stageColor = stage?.color ?? "#ffffff";

    stageCard.innerHTML = `
      <div class="stage-header">
        <input value="${stage?.name ?? "Новый этап"}" data-stage-field="name">
        <input type="date" value="${
          stage?.start_date ?? ""
        }" data-stage-field="start_date">
        <input type="date" value="${
          stage?.end_date ?? ""
        }" data-stage-field="end_date">
        <input type="number" value="${
          stage?.sort_order ?? 1
        }" data-stage-field="sort_order">
        <input type="color" value="${
          stage?.color ?? "#ffffff"
        }" data-stage-field="color">
        <button class="delete-stage-btn">✕</button>
      </div>
      <div class="tasks"></div>
      <button class="add-task-btn">+ Добавить задачу</button>
    `;
    stagesContainer.appendChild(stageCard);

    // Если передан объект stage с задачами — рендерим их
    if (stage?.tasks) {
      const tasksContainer = stageCard.querySelector(".tasks");
      stage.tasks.forEach((task) => addTask(tasksContainer, task));
    }

    return stageCard;
  }

  //  Отрисовка существующих этапов с задачами
  document.querySelectorAll(".stage-card").forEach((stageCard) => {
    const stageId = Number(stageCard.dataset.stageId);
    console.log("stageCard id=", stageId);

    const stageData = window.originalProjectData.find((s) => s.id === stageId);
    console.log("stageData:", stageData);
    if (!stageData) return;

    (stageData.tasks || []).forEach((task) => {
      console.log("Добавляем задачу:", task);
      addTask(stageCard, task);
    });
  });

  //  Добавление нового этапа по кнопке
  document.getElementById("add-stage-btn").addEventListener("click", () => {
    addStage();
  });

  //  Делегирование кликов
  stagesContainer.addEventListener("click", (e) => {
    const stageCard = e.target.closest(".stage-card");
    if (!stageCard) return;

    if (e.target.classList.contains("delete-stage-btn")) {
      stageCard.remove();
      return;
    }

    if (e.target.classList.contains("add-task-btn")) {
      addTask(stageCard);
      return;
    }

    if (e.target.classList.contains("delete-task-btn")) {
      e.target.closest(".task").remove();
      return;
    }
  });

  //  Делегирование изменения роли
  stagesContainer.addEventListener("change", (e) => {
    if (e.target.dataset.taskField === "role_id") {
      const task = e.target.closest(".task");
      const role = e.target.value;
      const executorsSelect = task.querySelector(
        '[data-task-field="executors"]'
      );

      if (!role) {
        executorsSelect.style.display = "none";
        executorsSelect.innerHTML = "";
        return;
      }

      const filteredExecutors = allExecutors.filter((u) => u.role_id == role);

      executorsSelect.innerHTML = filteredExecutors
        .map((u) => `<option value="${u.id}">${u.name}</option>`)
        .join("");
      executorsSelect.style.display = "inline-block";
    }
  });

  //  Функция добавления задачи
  function addTask(stageCard, task = null) {
    const tasksContainer = stageCard.querySelector(".tasks");
    const taskId = task ? task.id : nextTempTaskId--;

    const taskDiv = document.createElement("div");
    taskDiv.className = "task";
    taskDiv.dataset.taskId = taskId;

    // если task есть, подставляем значения
    const title = task ? task.title : "Новая задача";
    const description = task ? task.description : "";
    const planned_hours = task ? task.planned_hours : 1;
    const priority = task ? task.priority : "Обычный";
    const role_id = task ? task.role_id : "";
    const executors = task ? task.executors : [];

    console.log("role_id из задачи:", role_id, "тип:", typeof role_id);
    allExecutors.forEach((r) => {
      console.log(
        "r.id:",
        r.id,
        "тип:",
        r.name,
        "role:",
        r.role_id,
        "role_id:",
        role_id
      );
    });
    taskDiv.innerHTML = `
    <input class="title_task" value="${title}" data-task-field="title">
    <textarea data-task-field="description">${description}</textarea>
    <div class="bottom_task">
      <input type="number" value="${planned_hours}" data-task-field="planned_hours">
      <select data-task-field="priority">
        <option value="Низкий" ${
          priority === "Низкий" ? "selected" : ""
        }>Низкий</option>
        <option value="Обычный" ${
          priority === "Обычный" ? "selected" : ""
        }>Обычный</option>
        <option value="Высокий" ${
          priority === "Высокий" ? "selected" : ""
        }>Высокий</option>
      </select>
      <select data-task-field="role_id">
        <option value="">Выберите роль</option>
        ${executorRoles
          .map(
            (r) =>
              `<option value="${r.id}" ${r.id === role_id ? "selected" : ""}>${
                r.name
              }</option>`
          )
          .join("")}
      </select>
      <select data-task-field="executors" style="${
        role_id ? "display:inline-block;" : "display:none;"
      } width:20vw;" multiple>
        ${allExecutors
          .filter((u) => u.role_id === role_id)
          .map(
            (u) =>
              `<option value="${u.id}" ${
                executors.includes(u.id) ? "selected" : ""
              }>${u.name}</option>`
          )
          .join("")}
      </select>
      <button class="delete-task-btn">✕</button>
    </div>
  `;

    tasksContainer.appendChild(taskDiv);
  }

  //  Сохранение проекта
  document.getElementById("save-project-btn").addEventListener("click", () => {
    const projectData = {
      id: projectId,
      name: document.querySelector("[data-project-field='name']").value,
      description: document.querySelector("[data-project-field='description']")
        .value,
      planned_budget: document.querySelector(
        "[data-project-field='planned_budget']"
      ).value,
      dates: document.querySelector("[data-project-field='dates']").value,
      status: document.querySelector("[data-project-field='status']").value,
      stages: [],
    };

    document.querySelectorAll(".stage-card").forEach((stage) => {
      const stageData = {
        id: Number(stage.dataset.stageId),
        name: stage.querySelector("[data-stage-field='name']").value,
        start_date: stage.querySelector("[data-stage-field='start_date']")
          .value,
        end_date: stage.querySelector("[data-stage-field='end_date']").value,
        sort_order: stage.querySelector("[data-stage-field='sort_order']")
          .value,
        color: stage.querySelector("[data-stage-field='color']").value,
        tasks: [],
      };

      stage.querySelectorAll(".task").forEach((task) => {
        const executorsSelect = task.querySelector(
          "[data-task-field='executors']"
        );
        stageData.tasks.push({
          id: Number(task.dataset.taskId),
          title: task.querySelector("[data-task-field='title']").value,
          description: task.querySelector("[data-task-field='description']")
            .value,
          planned_hours: task.querySelector("[data-task-field='planned_hours']")
            .value,
          priority: task.querySelector("[data-task-field='priority']").value,
          role_id:
            task.querySelector("[data-task-field='role_id']").value || null,
          executors: executorsSelect
            ? Array.from(executorsSelect.selectedOptions).map((opt) =>
                Number(opt.value)
              )
            : [],
        });
      });

      projectData.stages.push(stageData);
    });

    // Формируем изменения
    const changes = {
      project: {},
      stages: { insert: [], update: [], delete: [] },
      tasks: { insert: [], update: [], delete: [] },
    };

    // Cравниваем проект
    for (let key of [
      "name",
      "description",
      "planned_budget",
      "dates",
      "status",
    ]) {
      if (
        !originalData ||
        originalData[key] === undefined ||
        projectData[key] !== originalData[key]
      ) {
        changes.project[key] = projectData[key];
      }
    }

    const originalStages = (originalData?.stages || []).reduce((acc, s) => {
      acc[s.id] = s;
      return acc;
    }, {});
    const currentStageIds = projectData.stages.map((s) => s.id);

    console.log(originalStages, currentStageIds);

    projectData.stages.forEach((stage) => {
      if (stage.id < 0) {
        changes.stages.insert.push(stage);
      } else {
        const orig = originalStages[stage.id];

        if (!orig) {
          changes.stages.update.push(stage);
        } else if (
          ["name", "start_date", "end_date", "sort_order", "color"].some(
            (k) => stage[k] != orig[k]
          )
        ) {
          changes.stages.update.push(stage);
        }

        const origTasks = (orig?.tasks || []).reduce((acc, t) => {
          acc[t.id] = t;
          return acc;
        }, {});
        const currentTaskIds = stage.tasks.map((t) => Number(t.id));

        stage.tasks.forEach((task) => {
          if (task.id < 0) {
            task.stage_id = stage.id;
            changes.tasks.insert.push(task);
          } else {
            if (!(task.id in origTasks)) {
              changes.tasks.update.push(task);
            } else {
              const origTask = origTasks[task.id];

              if (
                [
                  "title",
                  "description",
                  "planned_hours",
                  "priority",
                  "role_id",
                ].some((k) => task[k] != origTask[k])
              ) {
                changes.tasks.update.push(task);
              }

              const origExecutors = (origTask.executors || []).sort().join(",");
              const currExecutors = (task.executors || []).sort().join(",");
              if (origExecutors !== currExecutors) {
                changes.tasks.update.push(task);
              }
            }
          }
        });

        console.log("origTasks:", origTasks, "currentTaskIds:", currentTaskIds);

        for (let id in origTasks) {
          if (!currentTaskIds.includes(Number(id))) {
            changes.tasks.delete.push({ id: Number(id) });
          }
        }
      }
    });

    console.log(
      "currentStageIds:",
      currentStageIds,
      "originalStages:",
      originalStages
    );

    for (let id in originalStages) {
      if (!currentStageIds.includes(Number(id)))
        changes.stages.delete.push({ id: Number(id) });
    }

    console.log("Отправка на сервер:", changes);

    // Отправка на сервер
    fetch(`/project/${projectId}/update`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(changes),
    })
      .then((res) =>
        res.ok
          ? /*location.reload()*/ alert("Успешно")
          : alert("Ошибка при сохранении проекта")
      )
      .catch((err) => {
        console.error(err);
        alert("Ошибка при отправке данных на сервер");
      });
  });

  //  Отмена изменений
  document
    .getElementById("cancel-project-btn")
    .addEventListener("click", () => {
      location.reload();
    });

  // Удаление проекта
  document
    .getElementById("delete-project-btn")
    ?.addEventListener("click", () => {
      const projectId =
        document.querySelector("main.content").dataset.projectId;

      const confirmed = confirm(
        "Вы уверены, что хотите удалить проект?\n\n" +
          "Будут удалены ВСЕ этапы и задачи.\n" +
          "Это действие невозможно отменить."
      );

      if (!confirmed) return;

      fetch(`/project/${projectId}/delete`, {
        method: "DELETE",
        headers: {
          "Content-Type": "application/json",
        },
      })
        .then((res) => {
          if (res.ok) {
            alert("Проект удалён");
            window.location.href = "/projects";
          } else {
            alert("Ошибка при удалении проекта");
          }
        })
        .catch((err) => {
          console.error(err);
          alert("Ошибка связи с сервером");
        });
    });
});
