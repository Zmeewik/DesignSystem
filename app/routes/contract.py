
import os

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.db import get_db
from app.routes.select_role import (PROJECT_PERMISSIONS, get_active_role,
                                    get_roles_for_user, get_user_id_by_email)
from app.routes.tasks import get_executor_roles, get_executors, group_stages
from app.security import decrypt, encrypt, hash_email

templates = Jinja2Templates(directory="app/templates")

router = APIRouter()

@router.get("/project/{project_id}/contracts")
def project_contract_page(request: Request, project_id: int):
    user_email = request.session.get("user")
    if not user_email:
        return RedirectResponse(url="/login", status_code=303)

    user_id = get_user_id_by_email(user_email)
    role = get_active_role(user_id)

    conn = get_db()
    cur = conn.cursor()

    # Получаем проект
    cur.execute("""
        SELECT id, name, client_id, manager_id, lawyer_id
        FROM projects
        WHERE id = %s
    """, (project_id,))
    project = cur.fetchone()
    if not project:
        raise HTTPException(404, "Проект не найден")

    # Ищем контракт по этому проекту
    cur.execute("""
        SELECT 
            c.id,
            c.project_id,
            c.path,
            c.signed_by_client_at,
            c.signed_by_manager_at,
            c.amount,
            c.signature_confirmed
        FROM contracts c
        WHERE c.project_id = %s
        LIMIT 1
    """, (project_id,))
    contract = cur.fetchone()

    contract_data = None
    contract_text = ""
    contract_id = None

    if contract:
        contract_id, _, encrypted_path, signed_client, signed_manager, amount, confirmed = contract

        # Расшифровываем и читаем текст договора
        if encrypted_path:
            real_path = decrypt(encrypted_path)
            try:
                with open(real_path, "r", encoding="utf-8") as f:
                    contract_text = f.read()
            except FileNotFoundError:
                contract_text = "Файл договора не найден"

        contract_data = {
            "id": contract_id,
            "project_id": project_id,
            "signed_by_client": signed_client,
            "signed_by_manager": signed_manager,
            "amount": amount,
            "confirmed": confirmed,
            "text": contract_text
        }

    cur.close()
    conn.close()

    return templates.TemplateResponse(
        "Lawyer/contract.html",
        {
            "request": request,
            "project_id": project_id,
            "project_name": project[1],
            "contract": contract_data, 
            "role": role,
            "text": contract_text,
            "contract_id": contract_id,
            "user": user_email
        }
    )




@router.post("/project/{project_id}/contracts/save")
def save_contract(
    request: Request,
    project_id: int,
    text: str = Form(...)
):
    user_email = request.session.get("user")
    user_id = get_user_id_by_email(user_email)
    role = get_active_role(user_id)

    if role == "Менеджер":
        raise HTTPException(403, "Менеджер не может редактировать договор")

    conn = get_db()
    cur = conn.cursor()

    # Находим существующий договор
    cur.execute("""
        SELECT c.id, c.path
        FROM contracts c 
        WHERE c.project_id = %s
        LIMIT 1
    """, (project_id,))
    row = cur.fetchone()

    if not row:
        raise HTTPException(404, "Договор не найден")

    contract_id, encrypted_path = row

    # Фиксированный путь для файла
    contract_dir = f"data/contracts/{contract_id}"
    os.makedirs(contract_dir, exist_ok=True)
    file_path = f"{contract_dir}/contract.txt"

    # Перезаписываем существующий файл
    with open(file_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)

    conn.commit()
    cur.close()
    conn.close()

    return RedirectResponse(
        f"/project/{project_id}/contracts",
        status_code=303
    )



@router.get("/project/{project_id}/contracts/download")
def download_contract(project_id: int):
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        SELECT c.path
        FROM contracts c
        WHERE c.project_id = %s
        LIMIT 1
    """, (project_id,))
    row = cur.fetchone()

    cur.close()
    conn.close()

    if not row or not row[0]:
        raise HTTPException(404, "Договор не найден")

    real_path = decrypt(row[0])

    if not os.path.exists(real_path):
        raise HTTPException(404, "Файл договора не найден")

    return FileResponse(
        real_path,
        filename="contract.txt",
        media_type="text/plain"
    )