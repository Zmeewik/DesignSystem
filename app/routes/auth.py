
from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import JSONResponse
from psycopg2 import errors

from app.db import get_db
from app.routes.select_role import get_user_id_by_email
from app.security import (decrypt, encrypt, hash_email, hash_password,
                          verify_password)

router = APIRouter()


@router.post("/register")
def register(request: Request, email: str = Form(...), password: str = Form(...)):
    email_enc = encrypt(email)
    email_hash = hash_email(email)
    password_hash = hash_password(password)

    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO users (email_hash, email_encrypted, password_hash)
            VALUES (%s, %s, %s)
            RETURNING id
            """,
            (email_hash, email_enc, password_hash)
        )
        user_id = cur.fetchone()[0]

        # Получаем id роли "Клиент"
        cur.execute("SELECT id FROM roles WHERE name = %s", ("Клиент",))
        role_row = cur.fetchone()
        if role_row:
            role_id = role_row[0]
            cur.execute(
                "INSERT INTO user_roles (user_id, role_id) VALUES (%s, %s)",
                (user_id, role_id)
            )

        conn.commit()
        cur.close()

        request.session["user"] = email
        log_event(conn, user_id, "Создание", request=request, success=True)
        return {"status": "ok"}

    except errors.UniqueViolation:
        conn.rollback()
        log_event(conn, None, "Создание", changed_fields="Email уже существует", request=request, success=False)
        return JSONResponse({"status": "error", "message": "Email уже существует"}, status_code=400)
    except Exception as e:
        conn.rollback()
        log_event(conn, None, "Создание", changed_fields=str(e), request=request, success=False)
        return JSONResponse({"status": "error", "message": "Ошибка регистрации"}, status_code=400)
    finally:
        conn.close()



@router.post("/login")
def login(request: Request, email: str = Form(...), password: str = Form(...)):
    # Хэшируем email
    email_h = hash_email(email)

    # Получаем хэш пароля из БД
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "SELECT password_hash, id FROM users WHERE email_hash = %s",
        (email_h,)
    )
    row = cur.fetchone()
    cur.close()
        
    # Проверяем пароль
    if not row or not verify_password(password, row[0]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    user_id = row[1]
    try:
        request.session["user"] = email
        log_event(conn, user_id, "Вход", request=request, success=True)
        return {"status": "ok"}
    except Exception as e:
        conn.rollback()
        log_event(conn, user_id, "Вход", request=request, success=False)
        raise HTTPException(400, "Ошибка авторизации")
    finally:
        conn.close()


@router.post("/logout")
def logout(request: Request):
    # Очищаем сессию
    email = request.session.get("user")
    user_id = get_user_id_by_email(email) if email else None
    request.session.clear()

    conn = get_db()
    log_event(conn, user_id, "Выход", request=request, success=True)
    conn.close()
    return {"status": "ok"}

def log_event(
    conn,
    user_id: int | None,
    event_type: str,
    changed_fields: str = None,
    request: Request = None,
    success: bool = True
):
    ip_address = request.client.host if request else None
    client_info = str(request.headers.get("user-agent")) if request else None
    result = "success" if success else "error"

    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO audit_logs (user_id, event_type, result, ip_address, client_info)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (user_id, event_type, result, ip_address, client_info)
    )
    conn.commit()
    conn.close()
