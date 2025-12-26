from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.db import get_db
from app.security import hash_email

router = APIRouter()

PROJECT_PERMISSIONS = {
    "Клиент": {
        "view_project": True,
        "messages": True,
        "contract": True,
        "roadmap": True,
        "edit_project": False,
        "tasks": False,
    },
    "Менеджер": {
        "view_project": True,
        "messages": True,
        "contract": True,
        "roadmap": True,
        "edit_project": True,
        "tasks": True,
    },
    "Юрист": {
        "view_project": False,
        "messages": False,
        "contract": True,
        "roadmap": False,
        "edit_project": False,
        "tasks": False,
    },
    "Исполнитель": {
        "view_project": True,
        "messages": False,
        "contract": False,
        "roadmap": True,
        "edit_project": False,
        "tasks": True,
    },
        "Внешний исполнитель": {
        "view_project": True,
        "messages": False,
        "contract": False,
        "roadmap": True,
        "edit_project": False,
        "tasks": True,
    }
}

# Возвращает ID пользователя по email
def get_user_id_by_email(email: str):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE email_hash = %s", (hash_email(email),))
    row = cur.fetchone()
    cur.close()
    conn.close()
    if row:
        return row[0]
    return None

# Возвращает список ролей пользователя с URL для редиректа
def get_roles_for_user(user_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT r.id, r.name, r.description, r.access_level
        FROM roles r
        JOIN user_roles ur ON r.id = ur.role_id
        WHERE ur.user_id = %s
    """, (user_id,))
    rows = cur.fetchall()
    cur.close()
    conn.close()

    roles = []
    for r in rows:
        role_id, name, description, access_level = r
        redirect_url = "/" 
        if name.lower() == "клиент": redirect_url = "/projects"
        if name.lower() == "менеджер": redirect_url = "/projects"
        if name.lower() == "руководитель": redirect_url = ""
        if name.lower() == "исполнитель": redirect_url = "/projects"
        if name.lower() == "аналитик": redirect_url = ""
        if name.lower() == "внешний исполнитель": redirect_url = ""
        if name.lower() == "отдел кадров": redirect_url = ""
        if name.lower() == "администратор": redirect_url = ""
        if name.lower() == "бухгалтер": redirect_url = "/projects"
        roles.append({
            "id": role_id,
            "name": name,
            "description": description,
            "redirect_url": redirect_url
        })
    return roles


def get_active_role(user_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT r.name
        FROM user_active_roles ar
        JOIN roles r ON ar.role_id = r.id
        WHERE ar.user_id = %s
    """, (user_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    return row[0] if row else None


@router.get("/select_role/{role_id}")
def select_role(role_id: int, request: Request):
    # Проверка пользователя
    email = request.session.get("user")
    if not email:
        return RedirectResponse("/login", 303)

    user_id = get_user_id_by_email(email)

    conn = get_db()
    cur = conn.cursor()

    # Получаем стандартый редирект
    cur.execute("""
        SELECT r.default_route
        FROM user_roles ur
        JOIN roles r ON r.id = ur.role_id
        WHERE ur.user_id = %s AND r.id = %s
    """, (user_id, role_id))

    row = cur.fetchone()
    if not row:
        raise HTTPException(403, "Роль недоступна")

    default_route = row[0] or "/"

    # Сохраняем активную роль
    cur.execute("""
        INSERT INTO user_active_roles (user_id, role_id)
        VALUES (%s, %s)
        ON CONFLICT (user_id)
        DO UPDATE SET role_id = EXCLUDED.role_id
    """, (user_id, role_id))

    conn.commit()
    cur.close()
    conn.close()

    return RedirectResponse(default_route, 303)
