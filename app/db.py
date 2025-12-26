import os

import psycopg2
from dotenv import load_dotenv

load_dotenv()

def get_db():
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
    )

def get_roles_for_user(user_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT r.id, r.name, r.description, r.default_route
        FROM roles r
        JOIN user_roles ur ON r.id = ur.role_id
        WHERE ur.user_id = %s
    """, (user_id,))
    rows = cur.fetchall()
    cur.close()
    conn.close()

    roles = []
    for role_id, name, description, default_route in rows:
        roles.append({
            "id": role_id,
            "name": name,
            "description": description,
            "redirect_url": default_route or "/"
        })
    return roles