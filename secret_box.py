# -*- coding: utf-8 -*-
"""🔐 خزنة المفاتيح (من نسخة 9.20): بتشفّر أي مفتاح (زي مفتاح يوتيوب) قبل ما يتحفظ في التخزين الدائم (الـGist).

التشفير بمكتبة cryptography (Fernet = AES-128 + توقيع HMAC) — المكتبة الأشهر في بايثون.
مفتاح التشفير نفسه مش بيتحفظ في أي حتة: بيتعمل وقت التشغيل من «كلمة سر السيرفر» (ADMIN_KEY في Secrets بتاعة Streamlit).
يعني اللي يشوف الـGist يلاقي كلام متلخبط، ومحدش يقدر يفكّه من غير Secrets بتاعة التطبيق.
لو ADMIN_KEY اتغيرت، المفتاح القديم مش هيتفك (unlock بترجع None) والتطبيق بيطلب تحطه تاني.
"""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

_SALT = "marsad-secret-box-v1|"


def _fernet(server_secret):
    if not server_secret:
        raise ValueError("مفيش كلمة سر للسيرفر (ADMIN_KEY) أتشفر بيها")
    raw = hashlib.sha256((_SALT + str(server_secret)).encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(raw))


def lock(text, server_secret):
    """النص ← كلام متشفّر ينفع يتحفظ في أي حتة"""
    return _fernet(server_secret).encrypt(str(text).encode("utf-8")).decode("ascii")


def unlock(token, server_secret):
    """الكلام المتشفّر ← النص الأصلي. None لو مش متشفّر بنفس كلمة السر أو باظ"""
    if not token or not server_secret:
        return None
    try:
        return _fernet(server_secret).decrypt(str(token).encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, TypeError):
        return None


def mask(key):
    """AIzaSy…Xy9Q — عشان تعرف إن ده مفتاحك من غير ما يبان كله"""
    k = str(key or "")
    return (k[:6] + "…" + k[-4:]) if len(k) > 12 else "••••"
