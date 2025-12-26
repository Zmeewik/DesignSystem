
from fastapi import APIRouter, HTTPException, Request
from fastapi.templating import Jinja2Templates

from app.db import get_db
from app.routes.select_role import get_active_role, get_user_id_by_email
from app.security import decrypt, encrypt, hash_email, try_decrypt

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")




@router.get("/admin/table/roles")
def get_roles_table(request: Request):
    user_id = get_user_id_by_email(request.session.get("user"))
    role = get_active_role(user_id)

    if role != "Администратор":
        raise HTTPException(403)

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        SELECT id, name, description, default_route, access_level
        FROM roles
        ORDER BY id
    """)
    rows = cur.fetchall()

    cur.close()
    conn.close()

    roles = [
        {
            "id": r[0],
            "name": r[1],
            "description": r[2],
            "default_route": r[3],
            "access_level": r[4],
        }
        for r in rows
    ]

    return templates.TemplateResponse(
        "Administrator/roles.html",
        {
        "request": request,
        "rows": roles
    })



@router.post("/admin/table/roles/save")
async def update_roles_table(request: Request):
    user_id = get_user_id_by_email(request.session.get("user"))
    role = get_active_role(user_id)

    if role != "Администратор":
        raise HTTPException(403)

    data = await request.json()

    insert_rows = data.get("insert", [])
    update_rows = data.get("update", [])
    delete_rows = data.get("delete", [])

    conn = get_db()
    cur = conn.cursor()

    try:
        #  Находим максимальный id (для новых записей)
        cur.execute("SELECT COALESCE(MAX(id), 0) FROM roles")
        max_id = cur.fetchone()[0]

        # INSERT
        for row in insert_rows:
            new_id = max_id + 1
            max_id += 1

            cur.execute("""
                SET audit.user_id = %s;
                INSERT INTO roles (id, name, description, default_route, access_level)
                VALUES (%s, %s, %s, %s, %s)
            """, (
                user_id,
                new_id,
                row.get("name"),
                row.get("description"),
                row.get("default_route"),
                row.get("access_level")
            ))

        # UPDATE
        for row in update_rows:
            cur.execute("""
                SET  audit.user_id = %s;
                UPDATE roles
                SET
                    name = %s,
                    description = %s,
                    default_route = %s,
                    access_level = %s
                WHERE id = %s
            """, (
                user_id,
                row.get("name"),
                row.get("description"),
                row.get("default_route"),
                row.get("access_level"),
                row.get("id")
            ))

        # DELETE
        for row in delete_rows:
            cur.execute("""
                SET audit.user_id = %s;
                DELETE FROM roles WHERE id = %s
            """, (user_id, row["id"]))

        conn.commit()
        return {"status": "ok"}

    except Exception as e:
        conn.rollback()
        import traceback
        traceback.print_exc()
        raise HTTPException(500, f"Ошибка: {str(e)}")
    finally:
        cur.close()
        conn.close()







@router.get("/admin/table/users")
def get_users_table(request: Request):
    admin_id = get_user_id_by_email(request.session.get("user"))
    admin_role = get_active_role(admin_id)

    if admin_role != "Администратор":
        raise HTTPException(403)

    conn = get_db()
    cur = conn.cursor()

    # Получаем всех пользователей
    cur.execute("""
        SELECT * FROM get_users_with_roles();
    """)
    rows = cur.fetchall()

    users = []
    for row in rows:
        users.append({
            "id": row[0],
            "first_name": try_decrypt(row[1]) if row[1] else "",
            "last_name": try_decrypt(row[2]) if row[2] else "",
            "middle_name": try_decrypt(row[3]) if row[3] else "",
            "email": try_decrypt(row[4]) if row[4] else "",
            "phone": try_decrypt(row[5]) if row[5] else "",
            "country": try_decrypt(row[6]) or "",
            "birth_date": str(row[7]) if row[7] else "",
            "email_confirmed": row[8],
            "account_status": row[9],
            "roles": row[10] or []
        })

    # Все возможные роли
    cur.execute("SELECT name FROM roles ORDER BY name")
    all_roles = [row[0] for row in cur.fetchall()]

    cur.close()
    conn.close()

    return templates.TemplateResponse(
        "Administrator/users.html",
        {
            "request": request,
            "users": users,
            "all_roles": all_roles
        }
    )


@router.post("/admin/users/update")
async def update_user(request: Request):
    admin_id = get_user_id_by_email(request.session.get("user"))
    admin_role = get_active_role(admin_id)

    if admin_role != "Администратор":
        raise HTTPException(403)

    data = await request.json()
    user_id = data.get("user_id")

    conn = get_db()
    cur = conn.cursor()

    try:
        # INSERT
        if user_id is None:  
            cur.execute("""
                INSERT INTO users (
                    first_name, last_name, middle_name, email_encrypted, phone_encrypted,
                    country, birth_date, email_confirmed, account_status
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """, (
                encrypt(data.get("first_name")),
                encrypt(data.get("last_name")),
                encrypt(data.get("middle_name")),
                encrypt(data.get("email")),
                encrypt(data.get("phone")),
                data.get("country"),
                data.get("birth_date") or None,
                data.get("email_confirmed"),
                data.get("account_status", "active")
            ))
            user_id = cur.fetchone()[0]
        # UPDATE
        else:  
            cur.execute("""
                UPDATE users
                SET
                    first_name = %s,
                    last_name = %s,
                    middle_name = %s,
                    email_encrypted = %s,
                    phone_encrypted = %s,
                    country = %s,
                    birth_date = %s,
                    email_confirmed = %s,
                    account_status = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
            """, (
                encrypt(data.get("first_name")),
                encrypt(data.get("last_name")),
                encrypt(data.get("middle_name")),
                encrypt(data.get("email")),
                encrypt(data.get("phone")),
                data.get("country"),
                data.get("birth_date") or None,
                data.get("email_confirmed"),
                data.get("account_status"),
                user_id
            ))

        # Обновляем роли
        cur.execute("DELETE FROM user_roles WHERE user_id = %s", (user_id,))
        for role_name in data.get("roles", []):
            cur.execute("""
                INSERT INTO user_roles (user_id, role_id)
                SELECT %s, r.id
                FROM roles r
                WHERE r.name = %s
            """, (user_id, role_name))

        conn.commit()
        return {"status": "ok"}

    except Exception as e:
        conn.rollback()
        raise HTTPException(500, str(e))
    finally:
        cur.close()
        conn.close()


@router.post("/admin/users/delete")
async def delete_user(request: Request):
    admin_id = get_user_id_by_email(request.session.get("user"))
    admin_role = get_active_role(admin_id)

    if admin_role != "Администратор":
        raise HTTPException(403)

    data = await request.json()
    user_id = data["user_id"]

    conn = get_db()
    cur = conn.cursor()

    try:
        # Меняем статус на deleted
        cur.execute("""
            UPDATE users
            SET account_status = 'deleted',
                deleted_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
        """, (user_id,))

        conn.commit()
        return {"status": "ok"}

    except Exception as e:
        conn.rollback()
        raise HTTPException(500, str(e))
    finally:
        cur.close()
        conn.close()