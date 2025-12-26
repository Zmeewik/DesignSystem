import os
from datetime import date

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from flask import json

from app.db import get_db
from app.routes.select_role import (PROJECT_PERMISSIONS, get_active_role,
                                    get_roles_for_user, get_user_id_by_email)
from app.routes.tasks import get_executor_roles, get_executors, group_stages
from app.security import encrypt, hash_email

templates = Jinja2Templates(directory="app/templates")

router = APIRouter()

@router.get("/project/create")
def project_create_page(request: Request):
    email = request.session.get("user")
    if not email:
        return RedirectResponse(url="/login", status_code=303)

    conn = get_db()
    cur = conn.cursor()
    # Получаем пользователя
    cur.execute("""
        SELECT id, first_name, last_name, middle_name, birth_date, phone_encrypted, email_confirmed
        FROM users
        WHERE email_hash = %s
    """, (hash_email(email),))
    user_row = cur.fetchone()
    if not user_row:
        cur.close()
        conn.close()
        raise HTTPException(status_code=404, detail="User not found")

    user_id, first_name, last_name, middle_name, birth_date, phone, email_confirmed = user_row

    # Проверка подтверждения аккаунта
    if not email_confirmed:
        cur.close()
        conn.close()
        raise HTTPException(status_code=403, detail="Аккаунт не подтверждён")

    # Проверяем возраст
    if birth_date is None:
        cur.close()
        conn.close()
        raise HTTPException(status_code=400, detail="Укажите дату рождения")
    age = (date.today() - birth_date).days // 365
    if age < 18:
        cur.close()
        conn.close()
        raise HTTPException(status_code=400, detail="Минимальный возраст 18 лет")

    # Проверяем обязательные поля
    if not first_name or not last_name or not phone:
        cur.close()
        conn.close()
        raise HTTPException(status_code=400, detail="Укажите ФИО и телефон")

    # Проверяем роль
    roles = get_roles_for_user(user_id)
    role_names = [role["name"] for role in roles]

    if "Клиент" in role_names:
        pass
    elif "Менеджер" in role_names:
        pass
    elif "Руководитель" in role_names:
        pass
    else:
        cur.close()
        conn.close()
        raise HTTPException(status_code=403, detail="Создание проекта недосутпно")

    cur.close()
    conn.close()
    return templates.TemplateResponse(
        "Client/project_create.html",
        {"request": request, "user": email}
    )


@router.post("/project/create")
def project_create(
    request: Request,
    name: str = Form(...),
    description: str = Form(None),
    start_date: str = Form(...),
    end_date: str = Form(None),
    planned_budget: float = Form(...),
    currency: str = Form(...),
):
    email = request.session.get("user")
    if not email:
        return RedirectResponse(url="/login", status_code=303)

    conn = get_db()
    cur = conn.cursor()
    # Получаем user_id
    cur.execute("SELECT id FROM users WHERE email_hash = %s", (hash_email(email),))
    row = cur.fetchone()
    if not row:
        cur.close()
        conn.close()
        raise HTTPException(status_code=404, detail="User not found")
    user_id = row[0]

    # Назначаем менеджера с минимальным количеством проектов
    cur.execute("""
        set audit.user_id = %s;
        SELECT get_free_manager_id();
    """, (user_id,))
    manager_row = cur.fetchone()
    manager_id = manager_row[0] if manager_row else None

    # Назначаем Юриста с минимальным количеством проектов
    cur.execute("""
        set audit.user_id = %s;
        SELECT get_free_lawyer_id();
    """, (user_id,))
    lawyer_id = cur.fetchone()
    lawyer_id = lawyer_id[0] if lawyer_id else None

    # Вставка проекта
    cur.execute("""
        INSERT INTO projects (client_id, manager_id, lawyer_id, name, description, start_date, end_date, planned_budget, currency)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id
    """, (user_id, manager_id, lawyer_id, name, description, start_date, end_date, planned_budget, currency))

    # Создание договора
    project_id = cur.fetchone()[0]
    
    cur.execute("""
        INSERT INTO contracts (project_id, path, contract_hash, amount)
        VALUES (%s, %s, %s, %s)
        RETURNING id
    """, (project_id, None, None, planned_budget))
    contract_id = cur.fetchone()[0]
    contract_dir = f"data/contracts/{contract_id}"
    os.makedirs(contract_dir, exist_ok=True)
    file_path = f"{contract_dir}/contract.txt"

    # Берем шаблон из файла
    template_path = "data/contracts/template/contract_template.txt"
    with open(template_path, "r", encoding="utf-8") as template_file:
        template_text = template_file.read()

    # Создаем файл договора на основе шаблона
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(template_text)
    
    encrypted_path = encrypt(file_path)
    cur.execute("""
        UPDATE contracts SET path = %s
        WHERE id = %s
    """, (encrypted_path, contract_id))

    conn.commit()
    cur.close()
    conn.close()

    return RedirectResponse(url="/projects", status_code=303)




# Получение списка проектов c фильтрацией БД
@router.get("/projects")
def projects_page(request: Request, q: str = Query(None)):
    email = request.session.get("user")
    if not email:
        return RedirectResponse("/login", 303)

    user_id = get_user_id_by_email(email)
    active_role = get_active_role(user_id)

    if not active_role:
        raise HTTPException(403, "Роль не выбрана")

    conn = get_db()
    cur = conn.cursor()

    base_query = """
        SELECT id, name, description
        FROM projects
        WHERE {field} = %s
    """
    params = [user_id]

    if q:
        base_query += " AND (name ILIKE %s OR description ILIKE %s)"
        params += [f"%{q}%", f"%{q}%"]

    base_query += " ORDER BY created_at DESC"

    if active_role == "Клиент":
        cur.execute(base_query.format(field="client_id"), params)

    elif active_role == "Менеджер":
        cur.execute(base_query.format(field="manager_id"), params)

    elif active_role == "Юрист":
        cur.execute(base_query.format(field="lawyer_id"), params)

    elif active_role == "Исполнитель" or active_role == "Внешний исполнитель":
        cur.execute("""
            SELECT * FROM get_user_executor_projects(%s);
        """, (user_id,))
    else:
        raise HTTPException(403, "Нет доступа к проектам")

    projects = [
        {"id": p[0], "name": p[1], "description": p[2]}
        for p in cur.fetchall()
    ]

    cur.close()
    conn.close()

    return templates.TemplateResponse(
        "Client/projects.html",
        {
            "request": request,
            "user": email,
            "projects": projects,
            "query": q,
            "role": active_role
        }
    )






def user_has_access_to_project(cur, user_id, project_id, role_name):
    if role_name == "Клиент":
        cur.execute("SELECT 1 FROM projects WHERE id=%s AND client_id=%s", (project_id, user_id))
    elif role_name == "Менеджер":
        cur.execute("SELECT 1 FROM projects WHERE id=%s AND manager_id=%s", (project_id, user_id))
    elif role_name == "Юрист":
        cur.execute("SELECT 1 FROM projects WHERE id=%s AND lawyer_id=%s", (project_id, user_id))
    elif role_name == "Исполнитель" or role_name == "Внешний исполнитель":
        cur.execute("""
            SELECT 1
            FROM users u
            JOIN executors e ON e.user_id = u.id
            JOIN task_executor te ON te.id_executor = e.executor_id
            JOIN tasks t ON t.id = te.id_task
            JOIN project_stages ps ON ps.id = t.stage_id
            WHERE u.id = %s AND ps.project_id = %s
            LIMIT 1
        """, (user_id, project_id))
    return cur.fetchone() is not None

# Просмотр конкретного проекта
@router.get("/project/{project_id}")
def project_detail(request: Request, project_id: int):
    email = request.session.get("user")
    if not email:
        return RedirectResponse("/login", 303)

    user_id = get_user_id_by_email(email)
    active_role = get_active_role(user_id)

    if not active_role:
        raise HTTPException(403, "Роль не выбрана")

    permissions = PROJECT_PERMISSIONS.get(active_role)

    if not permissions:
        raise HTTPException(403)

    conn = get_db()
    cur = conn.cursor()

    if not user_has_access_to_project(cur, user_id, project_id, active_role):
        raise HTTPException(403)

    cur.execute("""
            SELECT id, name, description, planned_budget, currency,
                start_date, end_date, status
            FROM projects
            WHERE id = %s
        """, (project_id,))
    row = cur.fetchone()

    cur.close()
    conn.close()

    if not row:
        raise HTTPException(404)

    project = {
        "id": row[0],
        "name": row[1],
        "description": row[2],
        "planned_budget": row[3],
        "currency": row[4],
        "start_date": row[5],
        "end_date": row[6],
        "status": row[7],
    }

    return templates.TemplateResponse(
        "Client/project_description.html",
        {
            "request": request,
            "user": email,
            "project": project,
            "permissions": permissions,
            "role": active_role
        }
    )







# Редактирование проекта
@router.get("/project/{project_id}/edit")
def project_edit(request: Request, project_id: int):
    user_id = get_user_id_by_email(request.session.get("user"))
    active_role = get_active_role(user_id)

    if active_role != "Менеджер":
        raise HTTPException(403, "Редактирование запрещено")

    conn = get_db()
    cur = conn.cursor()

    # Получаем проект
    cur.execute("""
        SELECT id, name, description, start_date, end_date, planned_budget, currency, status
        FROM projects
        WHERE id = %s AND manager_id = %s
    """, (project_id, user_id))
    row = cur.fetchone()
    if not row:
        raise HTTPException(404)
    project = {
        "id": row[0],
        "name": row[1],
        "description": row[2],
        "start_date": row[3],
        "end_date": row[4],
        "planned_budget": row[5],
        "currency": row[6],
        "status": row[7]
        }


    # Получаем этапы
    cur.execute("""
        SELECT id, name, start_date, end_date, sort_order, color
        FROM project_stages
        WHERE project_id = %s
        ORDER BY sort_order
    """, (project_id,))
    stages = cur.fetchall()

    # Получаем задачи
    cur.execute("""
        SELECT * FROM get_project_tasks(%s);
    """, (project_id,))
    tasks = cur.fetchall()

    cur.close()
    conn.close()

    stages_list = []
    for s in stages:
        stage_id = s[0]
        stage_tasks = [
            {
                "id": t[0],
                "stage_id": t[1],
                "title": t[2],
                "description": t[3],
                "planned_hours": t[4],
                "priority": t[5],
                "role_id": t[6],
                "executors": t[7] or []
            }
            for t in tasks if t[1] == stage_id
        ]
        stages_list.append({
            "id": stage_id,
            "name": s[1],
            "start_date": str(s[2]),
            "end_date": str(s[3]),
            "sort_order": s[4],
            "color": s[5],
            "tasks": stage_tasks
        })

    return templates.TemplateResponse(
        "Manager/project_edit.html",
        {
            "request": request,
            "project": project,
            "stages": group_stages(stages, tasks),
            "executor_roles": get_executor_roles(),
            "executors": get_executors(),
            "originalProjectData": json.dumps({
                **project,
                "stages": stages_list
            })
        }
    )


# Обновление всего проекта
@router.post("/project/{project_id}/update")
async def update_project(project_id: int, request: Request):
    user_email = request.session.get("user")
    if not user_email:
        raise HTTPException(403, "Не авторизован")
    
    active_role = get_active_role(user_id)
    if active_role != "Менеджер":
        raise HTTPException(403, "Редактирование запрещено")

    user_id = get_user_id_by_email(user_email)

    data = await request.json()

    conn = get_db()
    cur = conn.cursor()

    try:
        #  Обновление данных проекта 
        cur.execute("BEGIN")
        cur.execute("SET LOCAL audit.user_id = %s", (user_id,))

        if "project" in data and data["project"]:
            fields = data["project"]
            if fields:
                allowed_columns = ["name", "description", "planned_budget", "start_date", "end_date", "status"]
                update_fields = {k: v for k, v in fields.items() if k in allowed_columns}
                if update_fields:
                    set_clauses = ", ".join([f"{k} = %s" for k in update_fields.keys()])
                    values = list(update_fields.values()) + [project_id]
                    cur.execute(f"UPDATE projects SET {set_clauses} WHERE id = %s", values)


        #  Удаление задач 
        for task in data.get("tasks", {}).get("delete", []):
            cur.execute("DELETE FROM task_executor WHERE id_task = %s", (task["id"],))
            cur.execute("DELETE FROM tasks WHERE id = %s", (task["id"],))

        #  Добавление задач 
        for task in data.get("tasks", {}).get("insert", []):
            cur.execute("""
                    INSERT INTO tasks (stage_id, title, description, planned_hours, priority, role_id)
                    VALUES (%s,%s,%s,%s,%s,%s)
                """, (
                    task["stage_id"],
                    task["title"],
                    task["description"],
                    task["planned_hours"],
                    task["priority"],
                    task.get("role_id")
                ))

        #  Обновление задач 
        for task in data.get("tasks", {}).get("update", []):
            cur.execute("""
                UPDATE tasks
                SET title=%s,
                    description=%s,
                    planned_hours=%s,
                    priority=%s,
                    role_id=%s
                WHERE id=%s
            """, (
                task["title"],
                task["description"],
                task["planned_hours"],
                task["priority"],
                task.get("role_id"),
                task["id"],
            ))

            # Исполнители
            cur.execute("""
                SELECT e.user_id
                FROM task_executor te
                JOIN executors e ON e.executor_id = te.id_executor
                WHERE te.id_task = %s
            """, (task["id"],))

            old_users = {row[0] for row in cur.fetchall()}
            new_users = set(task.get("executors", []))

            to_add = new_users - old_users
            to_remove = old_users - new_users

            # Удалить лишних исполнителей
            if to_remove:
                cur.execute("""
                    DELETE FROM task_executor
                    USING executors
                    WHERE task_executor.id_executor = executors.executor_id
                    AND task_executor.id_task = %s
                    AND executors.user_id = ANY(%s)
                """, (task["id"], list(to_remove)))

            # Добавить новых исполнителей
            if to_add:
                cur.execute("""
                    SELECT executor_id, user_id
                    FROM executors
                    WHERE user_id = ANY(%s)
                """, (list(to_add),))

                for executor_id, user_id in cur.fetchall():
                    cur.execute("""
                        INSERT INTO task_executor (id_task, id_executor)
                        VALUES (%s, %s)
                    """, (task["id"], executor_id))

        #  Удаление стадий 
        for stage in data.get("stages", {}).get("delete", []):
            cur.execute("DELETE FROM tasks WHERE stage_id = %s", (stage["id"],))
            cur.execute("DELETE FROM project_stages WHERE id = %s", (stage["id"],))

        #  Добавление стадий 
        for stage in data.get("stages", {}).get("insert", []):
            start_date = normalize_date(stage.get("start_date"))
            end_date = normalize_date(stage.get("end_date"))
            cur.execute("""
                INSERT INTO project_stages (project_id, name, start_date, end_date, sort_order)
                VALUES (%s,%s,%s,%s,%s) RETURNING id
            """, (project_id, stage["name"], start_date, end_date, stage["sort_order"]))
            new_stage_id = cur.fetchone()[0]

            for task in stage.get("tasks", []):
                cur.execute("""
                    INSERT INTO tasks (stage_id, title, description, planned_hours, priority, role_id)
                    VALUES (%s,%s,%s,%s,%s,%s)
                    RETURNING id
                """, (
                    new_stage_id,
                    task["title"],
                    task["description"],
                    task["planned_hours"],
                    task["priority"],
                    task.get("role_id")
                ))
                new_task_id = cur.fetchone()[0]

                # Получаем список исполнителей
                executors = task.get("executors", [])
                if executors:
                    cur.execute("""
                        SELECT executor_id, user_id
                        FROM executors
                        WHERE user_id = ANY(%s::bigint[])
                    """, (executors,))

                    executor_map = {row[1]: row[0] for row in cur.fetchall()}

                    for user_id in executors:
                        executor_id = executor_map.get(user_id)
                        if not executor_id:
                            raise Exception(f"executor not found for user_id={user_id}")

                        cur.execute("""
                            INSERT INTO task_executor (id_task, id_executor)
                            VALUES (%s, %s)
                        """, (new_task_id, executor_id))
        
        #  Обновление стадий 
        for stage in data.get("stages", {}).get("update", []):
            cur.execute("""
                UPDATE project_stages
                SET name=%s, start_date=%s, end_date=%s, sort_order=%s
                WHERE id=%s
            """, (stage["name"], normalize_date(stage.get("start_date")), normalize_date(stage.get("end_date")), stage["sort_order"], stage["id"]))


        conn.commit()
        return {"status": "ok"}

    except Exception as e:
        conn.rollback()
        import traceback
        traceback.print_exc()
        raise
    finally:
        cur.close()
        conn.close()

def normalize_date(value):
    return value if value else None