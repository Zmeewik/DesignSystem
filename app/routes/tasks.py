from http.client import HTTPException

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates

from app.db import get_db
from app.routes.select_role import get_active_role, get_user_id_by_email
from app.security import decrypt, encrypt

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

# Группируем задачи в стадии
def group_stages(stages, tasks):
    stage_list = []

    for stage in stages:
        stage_id, name, start_date, end_date, sort_order, color = stage

        stage_tasks = []
        for t in tasks:
            if t[1] != stage_id:
                continue

            stage_tasks.append({
                "id": t[0],
                "stage_id": t[1],
                "title": t[2],
                "description": t[3] or "",
                "planned_hours": float(t[4]) if t[4] is not None else 0,
                "priority": t[5] or "Обычный",
                "role_id": t[6] or None,
                "executors": t[7] or []
            })

        stage_list.append({
            "id": stage_id,
            "name": name or "",
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
            "sort_order": sort_order or 1,
            "color": color or "#FFFFFF",
            "tasks": stage_tasks
        })

    return stage_list

# Получаем все роли исполнителей
def get_executor_roles():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, name
        FROM roles
        WHERE access_level IN ('Исполнитель', 'Внешний исполнитель')
        ORDER BY name
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [{"id": r[0], "name": r[1]} for r in rows]

# Получаем список исполнителей
def get_executors():
    """
    Возвращает список сотрудников с ролями Исполнитель или Внешний исполнитель
    """
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT u.id, u.first_name, u.last_name, r.name, r.id
        FROM users u
        JOIN user_roles ur ON u.id = ur.user_id
        JOIN roles r ON ur.role_id = r.id
        WHERE r.access_level IN ('Исполнитель', 'Внешний исполнитель')
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()

    executors = [{"id": r[0], "name": f"{decrypt(r[1])} {decrypt(r[2])}", "role": r[3], "role_id": r[4]} for r in rows]
    return executors


@router.get("/project/{project_id}/tasks")
def project_tasks(request: Request, project_id: int):
    user_email = request.session.get("user")
    user_id = get_user_id_by_email(user_email)
    role = get_active_role(user_id)

    conn = get_db()
    cur = conn.cursor()

    #  Проверка проекта 
    cur.execute("""
        SELECT id, name
        FROM projects
        WHERE id = %s
    """, (project_id,))
    project = cur.fetchone()
    if not project:
        raise HTTPException(404)

    #  Получаем этапы 
    cur.execute("""
        SELECT id, name, end_date, sort_order
        FROM project_stages
        WHERE project_id = %s
        ORDER BY sort_order
    """, (project_id,))
    stages = cur.fetchall()

    stages_data = []

    for stage_id, stage_name, stage_deadline, _ in stages:

        #  Задачи 
        if role == "Менеджер":
            cur.execute("""
                SELECT
                    t.id,
                    t.title,
                    t.description,
                    t.status,
                    t.priority,
                    t.created_at
                FROM tasks t
                WHERE t.stage_id = %s
            """, (stage_id,))
        else:
            cur.execute("""
                SELECT
                    t.id,
                    t.title,
                    t.description,
                    t.status,
                    t.priority,
                    t.created_at
                FROM tasks t
                JOIN task_executor te ON te.id_task = t.id
                JOIN executors e ON e.executor_id = te.id_executor
                WHERE t.stage_id = %s
                  AND e.user_id = %s
            """, (stage_id, user_id))

        rows = cur.fetchall()

        current_tasks = []
        done_tasks = []

        for r in rows:
            task_data = {
                "id": r[0],
                "title": r[1] or "Без названия",
                "description": r[2] or "",
                "status": r[3] or "Новая",
                "priority": r[4] or "Обычный",
                "created_at": r[5],
                "deadline": stage_deadline,
            }

            if task_data["status"] == "Выполнена":
                done_tasks.append(task_data)
            else:
                current_tasks.append(task_data)

        #  Сортировка 
        priority_order = {
            "Критический": 0,
            "Высокий": 1,
            "Обычный": 2,
            "Низкий": 3
        }

        def sort_tasks(tasks):
            return sorted(
                tasks,
                key=lambda t: (
                    priority_order.get(t["priority"], 3),
                    t["created_at"] or 0
                )
            )

        stages_data.append({
            "id": stage_id,
            "name": stage_name or "Без этапа",
            "deadline": stage_deadline,
            "current_tasks": sort_tasks(current_tasks),
            "done_tasks": sort_tasks(done_tasks),
        })

    cur.close()
    conn.close()

    return templates.TemplateResponse(
        "Manager/project_tasks.html",
        {
            "request": request,
            "project_id": project_id,
            "project_name": project[1],
            "stages": stages_data,
            "role": role,
            "user": user_email
        }
    )

@router.get("/task/{task_id}/details")
def get_task_details(request: Request, task_id: int):
    user_email = request.session.get("user")
    if not user_email:
        raise HTTPException(401, "Не авторизован")

    user_id = get_user_id_by_email(user_email)
    active_role = get_active_role(user_id)

    conn = get_db()
    cur = conn.cursor()

    # Получаем данные задачи
    cur.execute("""
        SELECT 
            t.id, t.title, t.description, t.planned_hours, t.status, t.rating,
            t.stage_id, t.role_id
        FROM tasks t
        WHERE t.id = %s
    """, (task_id,))
    task_row = cur.fetchone()

    if not task_row:
        raise HTTPException(404, "Задача не найдена")

    # Проверка доступа
    if active_role != "Менеджер":
        cur.execute("""
            SELECT 1 FROM task_executor te
            JOIN executors e ON e.executor_id = te.id_executor
            WHERE te.id_task = %s AND e.user_id = %s
        """, (task_id, user_id))
        if not cur.fetchone():
            raise HTTPException(403, "Нет доступа к этой задаче")

    # Формируем объект задачи
    task = {
        "id": task_row[0],
        "title": task_row[1] or "Без названия",
        "description": task_row[2] or "",
        "planned_hours": float(task_row[3]) if task_row[3] is not None else 1.0,
        "status": task_row[4] or "Новая",
        "rating": task_row[5] if task_row[5] is not None else None,
        "stage_id": task_row[6],
        "role_id": task_row[7] or ""
    }

    # Текущие исполнители задачи
    cur.execute("""
        SELECT e.user_id
        FROM task_executor te
        JOIN executors e ON e.executor_id = te.id_executor
        WHERE te.id_task = %s
    """, (task_id,))
    current_executors_ids = [row[0] for row in cur.fetchall()]

    # Все возможные исполнители проекта с их ролями
    cur.execute("""
        SELECT * FROM get_stage_executors(%s);
    """, (task["stage_id"],))

    all_executors = [
        {
            "id": row[0],
            "name": f"{decrypt(row[1])} {decrypt(row[2])}",
            "role": row[3]
        }
        for row in cur.fetchall()
    ]

    cur.close()
    conn.close()

    return JSONResponse({
        "task": task,
        "current_executors": current_executors_ids,
        "all_executors": all_executors
    })


# Сохранение изменений задачи
@router.post("/task/{task_id}/update")
def update_task(
    request: Request,
    task_id: int,
    title: str = Form(...),
    description: str = Form(None),
    planned_hours: float = Form(...),
    status: str = Form(...),
    rating: int = Form(None),
    executors: list[int] = Form(None)
):
    user_email = request.session.get("user")
    if not user_email:
        raise HTTPException(401, "Не авторизован")

    user_id = get_user_id_by_email(user_email)
    role = get_active_role(user_id)

    if user_id is None:
        raise HTTPException(401, "Не авторизован")

    if role != "Менеджер" and role != "Исполнитель" and role != "Внешний исполнитель":
        raise HTTPException(403, "Только менеджер может редактировать задачи")

    conn = get_db()
    cur = conn.cursor()

    # Обновляем основную информацию
    cur.execute("""
        set audit.user_id = %s;
        UPDATE tasks
        SET 
            title = %s,
            description = %s,
            planned_hours = %s,
            status = %s,
            rating = %s
        WHERE id = %s;
    """, (user_id, title, description, planned_hours, status, rating, task_id))

    # Обновляем исполнителей
    if executors is not None:
        # Удаляем старых
        cur.execute("DELETE FROM task_executor WHERE id_task = %s", (task_id,))

        # Добавляем новых
        for executor_user_id in executors:
            cur.execute("""
                SELECT executor_id FROM executors WHERE user_id = %s
            """, (executor_user_id,))
            executor_row = cur.fetchone()
            if executor_row:
                cur.execute("""
                    INSERT INTO task_executor (id_task, id_executor)
                    VALUES (%s, %s)
                """, (task_id, executor_row[0]))

    conn.commit()
    cur.close()
    conn.close()

    return JSONResponse({"status": "ok"})



# Удаление проекта
@router.delete("/project/{project_id}/delete")
def delete_project(
    request: Request,
    project_id: int
):
    user_email = request.session.get("user")
    if not user_email:
        raise HTTPException(401, "Не авторизован")

    user_id = get_user_id_by_email(user_email)
    role = get_active_role(user_id)

    if user_id is None:
        raise HTTPException(401, "Не авторизован")

    # Только менеджер может удалять проекты
    if role != "Менеджер":
        raise HTTPException(403, "Только менеджер может удалять проекты")

    conn = get_db()
    cur = conn.cursor()

    # Проверяем, что проект существует
    cur.execute("SELECT id FROM projects WHERE id = %s", (project_id,))
    if not cur.fetchone():
        cur.close()
        conn.close()
        raise HTTPException(404, "Проект не найден")

    # Удаление 
    # Удаляем исполнителей задач
    cur.execute("""
        set audit.user_id = %s;
        DELETE FROM task_executor
        WHERE id_task IN (
            SELECT t.id
            FROM tasks t
            JOIN project_stages s ON s.id = t.stage_id
            WHERE s.project_id = %s
        );
    """, (user_id, project_id,))

    # Удаляем задачи
    cur.execute("""
        set audit.user_id = %s;
        DELETE FROM tasks
        WHERE stage_id IN (
            SELECT id FROM project_stages WHERE project_id = %s
        );
    """, (user_id, project_id,))

    # Удаляем этапы
    cur.execute("""
        set audit.user_id = %s;
        DELETE FROM project_stages
        WHERE project_id = %s;
    """, (user_id, project_id,))

    # Удаляем контракт
    cur.execute("""
        set audit.user_id = %s;
        DELETE FROM contracts
        WHERE project_id = %s;
    """, (user_id, project_id,))

    # Удаляем сам проект
    cur.execute("""
        set audit.user_id = %s;
        DELETE FROM projects
        WHERE id = %s;
    """, (user_id, project_id,))

    conn.commit()
    cur.close()
    conn.close()

    return JSONResponse({"status": "ok"})