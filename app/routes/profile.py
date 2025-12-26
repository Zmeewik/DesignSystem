from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.countries import get_country_from_phone
from app.db import get_db
from app.security import (decrypt, encrypt, hash_email, hash_password,
                          verify_password)

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

@router.get("/profile")
def profile_page(request: Request):
    email = request.session.get("user")
    if not email:
        return RedirectResponse(url="/login", status_code=303)

    # Проверяем, есть ли запись пользователя
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, first_name, last_name, middle_name, birth_date, email_encrypted, phone_encrypted
        FROM users
        WHERE email_hash = %s
    """, (hash_email(email),))
    row = cur.fetchone()

    if not row:
        cur.close()
        conn.close()
        raise HTTPException(status_code=404, detail="User not found")

    # Считываем и расшифровываем данные пользователя
    user_id, first_name, last_name, middle_name, birth_date, email_enc, phone_enc = row
    user_data = {
        "first_name": decrypt(first_name),
        "last_name": decrypt(last_name),
        "middle_name": decrypt(middle_name),
        "birth_date": birth_date,
        "email": decrypt(email_enc),
        "phone": decrypt(phone_enc)
    }

    # Проверяем, есть ли запись исполнителя
    cur.execute("""
        SELECT account_number, bank_name, bik, corr_account, inn, snils, contract_path, salary, hourly_rate
        FROM executors
        WHERE user_id = %s
    """, (user_id,))
    executor_row = cur.fetchone()

    executor_data = None
    if executor_row:
        account_number, bank_name, bik, corr_account, inn, snils, contract_path, salary, hourly_rate = executor_row
        executor_data = {
            "account_number": account_number,
            "bank_name": bank_name,
            "bik": bik,
            "corr_account": corr_account,
            "inn": inn,
            "snils": snils,
            "contract_path": contract_path,
            "salary": salary,
            "hourly_rate": hourly_rate
        }
    
    cur.close()
    conn.close()

    return templates.TemplateResponse(
        "Authentification/profile.html",
        {"request": request, "user": email, "user_data": user_data, "executor_data": executor_data}
    )


@router.post("/profile/update")
def profile_update(
    request: Request,
    first_name: Optional[str] = Form(None),
    last_name: Optional[str] = Form(None),
    middle_name: Optional[str] = Form(None),
    phone: Optional[str] = Form(None),
    birth_date: Optional[str] = Form(None),
    old_password: Optional[str] = Form(None),
    new_password: Optional[str] = Form(None),
    new_password_repeat: Optional[str] = Form(None)
):
    # Проверка пользователя
    email_session = request.session.get("user")
    if not email_session:
        return RedirectResponse(url="/login", status_code=303)

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT password_hash, id
        FROM users
        WHERE email_hash = %s
    """, (hash_email(email_session),))
    row = cur.fetchone()

    if not row:
        cur.close()
        conn.close()
        raise HTTPException(status_code=404, detail="User not found")

    password_hash_db, user_id = row

    # Проверка смены пароля
    if old_password and new_password and new_password_repeat:
        if not verify_password(old_password, password_hash_db):
            cur.close()
            conn.close()
            raise HTTPException(status_code=400, detail="Старый пароль неверный")
        if new_password != new_password_repeat:
            cur.close()
            conn.close()
            raise HTTPException(status_code=400, detail="Новый пароль и повтор не совпадают")
        new_password_hash = hash_password(new_password)
    else:
        new_password_hash = password_hash_db

    # Обновляем данные
    if(phone):
        country = get_country_from_phone(phone)
        if country == "Неизвестно":
            cur.close()
            conn.close()
            raise HTTPException(status_code=404, detail="Неверный формат номера телефона")


    cur.execute("""
        UPDATE users
        SET first_name = %s,
            last_name = %s,
            middle_name = %s,
            phone_encrypted = %s,
            country = %s,
            birth_date = %s,
            password_hash = %s,
            updated_at = now()
        WHERE id = %s
    """, (
        encrypt(first_name) if first_name else None,
        encrypt(last_name) if last_name else None,
        encrypt(middle_name) if middle_name else None,
        encrypt(phone) if phone else None,
        encrypt(country) if phone else None,
        birth_date if birth_date else None,
        new_password_hash,
        user_id
    ))

    conn.commit()
    cur.close()
    conn.close()

    return RedirectResponse(url="/profile", status_code=303)




def get_user_id_by_email(email: str):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT password_hash, id
        FROM users
        WHERE email_hash = %s
    """, (hash_email(email),))
    row = cur.fetchone()
    return row[1] if row else None
    
