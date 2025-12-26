import hashlib
import os
import re
from base64 import b64decode, b64encode

from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from passlib.context import CryptContext

# Хэширование (Argon2)
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(password: str, hashed: str) -> bool:
    return pwd_context.verify(password, hashed)

def hash_email(email: str) -> str:
    email_norm = email.strip().lower()
    return hashlib.sha256(email_norm.encode()).hexdigest()

# AES-256 шифрование
AES_KEY_B64 = os.getenv("AES_KEY")
if not AES_KEY_B64:
    raise ValueError("AES_KEY не задан в .env")

AES_KEY = b64decode(AES_KEY_B64)
if len(AES_KEY) != 32:
    raise ValueError(f"AES_KEY должен быть 32 байта, а сейчас {len(AES_KEY)}")

def pad(data: bytes) -> bytes:
    pad_len = 16 - len(data) % 16
    return data + bytes([pad_len] * pad_len)

def unpad(data: bytes) -> bytes:
    pad_len = data[-1]
    return data[:-pad_len]

# Шифрование
def encrypt(text: str) -> str:
    if not text:
        return ""
    iv = get_random_bytes(16)
    cipher = AES.new(AES_KEY, AES.MODE_CBC, iv)
    ciphertext = cipher.encrypt(pad(text.encode()))
    print(ciphertext)
    return b64encode(iv + ciphertext).decode()

# Дешифрование
def decrypt(token: str) -> str:
    if not token:
        return ""
    raw = b64decode(token)
    iv = raw[:16]
    ciphertext = raw[16:]
    cipher = AES.new(AES_KEY, AES.MODE_CBC, iv)
    return unpad(cipher.decrypt(ciphertext)).decode()

# Попытка шифрования с проверкой
def try_decrypt(value: str | None) -> str:
    if not value:
        return ""

    cleaned = value.strip()
    if not re.match(r'^[A-Za-z0-9+/=]+$', cleaned):
        print(f"Поле не в base64: {repr(cleaned[:50])}...")
        return cleaned
    try:
        return decrypt(cleaned)
    except Exception as e:
        print(f"Ошибка decrypt: {e} | значение: {repr(cleaned[:50])}...")
        return cleaned