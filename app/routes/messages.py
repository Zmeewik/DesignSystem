from http.client import HTTPException

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.db import get_db
from app.routes.select_role import get_active_role, get_user_id_by_email
from app.security import decrypt, encrypt

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/messages/{object_type}/{object_id}")
def messages_page(
    request: Request,
    object_type: str,
    object_id: int
):
    user_email = request.session.get("user")
    if not user_email:
        return RedirectResponse(url="/login", status_code=303)

    user_id = get_user_id_by_email(user_email)

    conn = get_db()
    cur = conn.cursor()

    # Проверяем, есть ли у пользователя хотя бы одна роль
    cur.execute("""
        SELECT EXISTS (
            SELECT 1 
            FROM user_roles 
            WHERE user_id = %s
        )
    """, (user_id,))
    
    has_role = cur.fetchone()[0]

    if not has_role:
        cur.close()
        conn.close()
        return RedirectResponse(url="/select_role", status_code=303)

    cur.execute("""
        SELECT * FROM get_comments_with_role(%s, %s);
    """, (object_type, object_id))

    raw_messages = cur.fetchall()
    
    # Расшифровываем ФИО для каждого сообщения
    messages = []
    for row in raw_messages:
        text, date_formatted, first_enc, last_enc, role = row
        first_name = decrypt(first_enc) if first_enc else "—"
        last_name  = decrypt(last_enc)  if last_enc  else "—"
        messages.append((text, date_formatted, first_name, last_name, role))

    # Диалоги
    cur.execute("""
        SELECT DISTINCT
            n.object_id,
            n.object_type,
            n.message,
            n.created_at
        FROM notifications n
        WHERE n.recipient_id = %s
          AND n.object_type IS NOT NULL
        ORDER BY n.created_at DESC
    """, (user_id,))
    dialogs = cur.fetchall()

    cur.close()
    conn.close()

    return templates.TemplateResponse(
        "Manager/messages.html",
        {
            "request": request,
            "user": user_email,
            "messages": messages,
            "dialogs": dialogs,
            "object_id": object_id,
            "object_type": object_type
        }
    )


@router.post("/messages/send")
def send_message(
    request: Request,
    object_id: int = Form(...),
    object_type: str = Form(...),
    text: str = Form(...)
):
    user_email = request.session.get("user")
    user_id = get_user_id_by_email(user_email)

    if not text.strip():
        return RedirectResponse(request.headers["referer"], status_code=303)
    
    valid_types = {"projects", "tasks", "contracts"}
    if object_type not in valid_types:
        raise HTTPException(status_code=400, detail="Недопустимый тип объекта")

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO comments (user_id, object_id, text, object)
        VALUES (%s, %s, %s, %s)
    """, (user_id, object_id, text, object_type))

    conn.commit()
    cur.close()
    conn.close()

    return RedirectResponse(request.headers["referer"], status_code=303)
