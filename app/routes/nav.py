from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

from app.db import get_db
from app.routes.select_role import get_active_role, get_user_id_by_email
from app.security import hash_email

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/api/nav/menu")
def get_user_menu(request: Request):
    user_email = request.session.get("user")
    if not user_email:
        # Если пользователь не авторизован
        return {"menu": [
            {"path": "/", "title": "Главная"},
            {"path": "/register", "title": "Создать проект"}
        ]}

    user_id = get_user_id_by_email(user_email)
    active_role = get_active_role(user_id)

    conn = get_db()
    cur = conn.cursor()

    try:
        # Получаем все роли пользователя
        cur.execute("""
            SELECT r.name
            FROM user_roles ur
            JOIN roles r ON r.id = ur.role_id
            WHERE ur.user_id = %s
        """, (user_id,))
        user_roles = [row[0] for row in cur.fetchall()]

        # Если нет ролей
        if not user_roles:
            return {"menu": [
                {"path": "/", "title": "Главная"},
                {"path": "/register", "title": "Создать проект"}
            ]}

        # Получить активную роль пользователя
        role = get_active_role(user_id)

        # Собираем уникальные маршруты для роли
        cur.execute("""
            SELECT DISTINCT rr.route_path, rr.route_title, rr.sort_order
            FROM role_routes rr
            WHERE rr.role_name = %s
            ORDER BY rr.sort_order
        """, (role,))

        menu_items = [
            {"path": row[0], "title": row[1]}
            for row in cur.fetchall()
        ]

        # Финальное меню всегда содержит Главная
        final_menu = [{"path": "/", "title": "Главная"}]
        if not menu_items:
            final_menu.append({"path": "/register", "title": "Создать проект"})
        else:
            # Выбор роли, если >1 роли
            if len(user_roles) > 1:
                final_menu.append({"path": "/select_role", "title": "Выбор роли"})
            final_menu.extend(menu_items)

        return {"menu": final_menu}

    finally:
        cur.close()
        conn.close()