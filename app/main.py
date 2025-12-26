from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from app.routes import (administrating, auth, contract, messages, nav, profile,
                        projects, select_role, tasks)

BASE_DIR = Path(__file__).resolve().parent.parent


app = FastAPI()
app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static"
)

app.add_middleware(
    SessionMiddleware,
    secret_key="SUPER_SECRET_KEY_123"
)

templates = Jinja2Templates(directory=BASE_DIR / "app" / "templates")

app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(projects.router)
app.include_router(select_role.router)
app.include_router(tasks.router)
app.include_router(messages.router)
app.include_router(contract.router)
app.include_router(administrating.router)
app.include_router(nav.router)


# Рауты
@app.get("/")
def about_page(request: Request):
    return templates.TemplateResponse(
        "Authentification/about.html",
        {"request": request,
         "user": request.session.get("user")
         }
    )

@app.get("/register")
def register_page(request: Request):
    return templates.TemplateResponse(
        "Authentification/register.html",
        {"request": request}
    )


@app.get("/login")
def login_page(request: Request):
    return templates.TemplateResponse(
        "Authentification/login.html",
        {"request": request}
    )

@app.get("/select_role")
def select_role_page(request: Request):
    user_email = request.session.get("user")
    if not user_email:
        return RedirectResponse(url="/login", status_code=303)

    user_id = select_role.get_user_id_by_email(user_email)
    if not user_id:
        return RedirectResponse(url="/login", status_code=303)

    roles =  select_role.get_roles_for_user(user_id)

    return templates.TemplateResponse(
        "Authentification/select_role.html",
        {"request": request, "user": user_email, "roles": roles}
    )

