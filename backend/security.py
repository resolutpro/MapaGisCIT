"""Controles de seguridad compartidos por la API de CIT Mapper."""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
import io
import json
import logging
import os
import re
import secrets
import threading
import time
import zipfile
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Deque, Iterable
from urllib.parse import urlparse

from fastapi import HTTPException, Request, UploadFile, status
from openpyxl import load_workbook


LOGGER = logging.getLogger("cit_mapper.security")

SESSION_COOKIE = "cit_admin_session"
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 40 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 250
MAX_EXCEL_ROWS = 5_000
MAX_EXCEL_COLUMNS = 60
MAX_CELL_TEXT = 1_000
PASSWORD_ITERATIONS = 600_000
MIN_ADMIN_PASSWORD_LENGTH = 6

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SAFE_FILENAME = re.compile(r"[^A-Za-z0-9._ -]+")


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _csv_env(name: str) -> tuple[str, ...]:
    return tuple(value.strip() for value in os.getenv(name, "").split(",") if value.strip())


def _valid_password_hash(encoded: str) -> bool:
    try:
        scheme, iterations_raw, salt_b64, digest_b64 = encoded.split("$", 3)
        iterations = int(iterations_raw)
        salt = base64.urlsafe_b64decode(salt_b64.encode("ascii"))
        digest = base64.urlsafe_b64decode(digest_b64.encode("ascii"))
        return (
            scheme == "pbkdf2_sha256"
            and 300_000 <= iterations <= 2_000_000
            and 16 <= len(salt) <= 64
            and len(digest) == 32
        )
    except (ValueError, TypeError, UnicodeEncodeError, binascii.Error):
        return False


@dataclass(frozen=True)
class SecuritySettings:
    environment: str
    session_secret: str
    admin_password: str | None
    admin_password_hash: str | None
    session_minutes: int
    allowed_origins: tuple[str, ...]
    allowed_hosts: tuple[str, ...]
    public_directory_enabled: bool
    public_directory_fields: tuple[str, ...]
    enforce_db_tls: bool
    privacy_policy_url: str
    cookie_policy_url: str
    legal_notice_url: str

    @property
    def production(self) -> bool:
        return self.environment not in {"development", "test"}


def load_settings() -> SecuritySettings:
    environment = os.getenv("APP_ENV", "production").strip().lower()
    production = environment not in {"development", "test"}
    session_secret = os.getenv("SESSION_SECRET", "")
    admin_password = os.getenv("ADMIN_PASSWORD")
    admin_password_hash = os.getenv("ADMIN_PASSWORD_HASH")

    if production and (len(session_secret) < 32 or "sustituir" in session_secret.casefold()):
        raise RuntimeError("SESSION_SECRET debe configurarse con al menos 32 caracteres aleatorios")
    if production and admin_password:
        raise RuntimeError("ADMIN_PASSWORD en texto claro no está permitido en producción; usa ADMIN_PASSWORD_HASH")
    if production and not admin_password_hash:
        raise RuntimeError("Configura ADMIN_PASSWORD_HASH antes de publicar")
    if admin_password_hash and not _valid_password_hash(admin_password_hash):
        raise RuntimeError("ADMIN_PASSWORD_HASH no tiene un formato PBKDF2 válido")
    if not session_secret:
        session_secret = secrets.token_urlsafe(48)
        LOGGER.warning("SESSION_SECRET efímero: las sesiones se perderán al reiniciar")

    session_minutes = int(os.getenv("SESSION_MINUTES", "30"))
    if not 5 <= session_minutes <= 480:
        raise RuntimeError("SESSION_MINUTES debe estar entre 5 y 480")

    allowed_origins = _csv_env("ALLOWED_ORIGINS")
    if any("*" in origin for origin in allowed_origins):
        raise RuntimeError("ALLOWED_ORIGINS no puede contener '*' ")
    for origin in allowed_origins:
        parsed_origin = urlparse(origin)
        if (
            (production and parsed_origin.scheme != "https")
            or not parsed_origin.netloc
            or parsed_origin.path not in {"", "/"}
            or parsed_origin.params
            or parsed_origin.query
            or parsed_origin.fragment
        ):
            raise RuntimeError("ALLOWED_ORIGINS contiene un origen no válido")

    allowed_hosts = _csv_env("ALLOWED_HOSTS")
    replit_domain = os.getenv("REPLIT_DEV_DOMAIN", "").strip()
    if replit_domain and replit_domain not in allowed_hosts:
        allowed_hosts += (replit_domain,)
    if not allowed_hosts:
        allowed_hosts = ("localhost", "127.0.0.1") if not production else ()
    if production and not allowed_hosts:
        raise RuntimeError("Configura ALLOWED_HOSTS con el dominio público")
    if any("*" in host for host in allowed_hosts):
        raise RuntimeError("ALLOWED_HOSTS no puede contener '*'")
    if production and any(
        not re.fullmatch(r"[A-Za-z0-9.-]+", host) or ".." in host or host.startswith(".")
        for host in allowed_hosts
    ):
        raise RuntimeError("ALLOWED_HOSTS contiene un host no válido")

    public_fields = _csv_env("PUBLIC_DIRECTORY_FIELDS") or (
        "territorio",
        "nombre_cit",
    )
    valid_fields = {
        "territorio",
        "nombre_cit",
        "direccion_postal",
        "persona_contacto",
        "correo_contacto",
        "telefono",
    }
    if not set(public_fields).issubset(valid_fields):
        raise RuntimeError("PUBLIC_DIRECTORY_FIELDS contiene campos desconocidos")

    policy_urls = {
        "PRIVACY_POLICY_URL": os.getenv("PRIVACY_POLICY_URL", "").strip(),
        "COOKIE_POLICY_URL": os.getenv("COOKIE_POLICY_URL", "").strip(),
        "LEGAL_NOTICE_URL": os.getenv("LEGAL_NOTICE_URL", "").strip(),
    }
    if production and any(not value for value in policy_urls.values()):
        raise RuntimeError("Configura PRIVACY_POLICY_URL, COOKIE_POLICY_URL y LEGAL_NOTICE_URL")
    for name, value in policy_urls.items():
        parsed_policy = urlparse(value)
        if value and (
            parsed_policy.scheme != "https"
            or not parsed_policy.netloc
            or parsed_policy.hostname in {"example.com", "example.net", "example.org"}
        ):
            raise RuntimeError(f"{name} debe ser una URL HTTPS absoluta")

    return SecuritySettings(
        environment=environment,
        session_secret=session_secret,
        admin_password=admin_password,
        admin_password_hash=admin_password_hash,
        session_minutes=session_minutes,
        allowed_origins=allowed_origins,
        allowed_hosts=allowed_hosts,
        public_directory_enabled=_env_bool("PUBLIC_DIRECTORY_ENABLED", False),
        public_directory_fields=public_fields,
        enforce_db_tls=_env_bool("DB_SSL_REQUIRE", production),
        privacy_policy_url=policy_urls["PRIVACY_POLICY_URL"] or "/privacidad",
        cookie_policy_url=policy_urls["COOKIE_POLICY_URL"] or "/cookies",
        legal_notice_url=policy_urls["LEGAL_NOTICE_URL"] or "/aviso-legal",
    )


def hash_admin_password(password: str) -> str:
    """Genera un valor PBKDF2 para ADMIN_PASSWORD_HASH."""
    if len(password) < MIN_ADMIN_PASSWORD_LENGTH:
        raise ValueError(
            f"La contraseña administrativa debe tener al menos {MIN_ADMIN_PASSWORD_LENGTH} caracteres"
        )
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)
    return "pbkdf2_sha256${}${}${}".format(
        PASSWORD_ITERATIONS,
        base64.urlsafe_b64encode(salt).decode("ascii"),
        base64.urlsafe_b64encode(digest).decode("ascii"),
    )


def verify_admin_password(candidate: str, settings: SecuritySettings) -> bool:
    if len(candidate) > 256:
        return False
    if settings.admin_password_hash:
        try:
            scheme, iterations, salt_b64, digest_b64 = settings.admin_password_hash.split("$", 3)
            iterations_int = int(iterations)
            if scheme != "pbkdf2_sha256" or not 300_000 <= iterations_int <= 2_000_000:
                return False
            salt = base64.urlsafe_b64decode(salt_b64.encode("ascii"))
            expected = base64.urlsafe_b64decode(digest_b64.encode("ascii"))
            actual = hashlib.pbkdf2_hmac(
                "sha256", candidate.encode("utf-8"), salt, iterations_int
            )
            return hmac.compare_digest(actual, expected)
        except (ValueError, TypeError, UnicodeEncodeError, binascii.Error):
            return False
    return bool(settings.admin_password) and secrets.compare_digest(candidate, settings.admin_password)


def create_admin_session(settings: SecuritySettings) -> tuple[str, str, int]:
    now = datetime.now(timezone.utc)
    csrf = secrets.token_urlsafe(32)
    expires = now + timedelta(minutes=settings.session_minutes)
    payload = {
        "sub": "cit-admin",
        "role": "admin",
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
        "csrf": csrf,
        "jti": secrets.token_urlsafe(16),
    }
    encoded_payload = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    ).rstrip(b"=")
    signature = hmac.new(
        settings.session_secret.encode("utf-8"), encoded_payload, hashlib.sha256
    ).digest()
    token = encoded_payload.decode("ascii") + "." + base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
    return token, csrf, settings.session_minutes * 60


def decode_admin_session(token: str, settings: SecuritySettings) -> dict:
    try:
        if len(token) > 4096:
            raise ValueError("token demasiado largo")
        payload_part, signature_part = token.split(".", 1)
        encoded_payload = payload_part.encode("ascii")
        supplied_signature = base64.urlsafe_b64decode(signature_part + "=" * (-len(signature_part) % 4))
        expected_signature = hmac.new(
            settings.session_secret.encode("utf-8"), encoded_payload, hashlib.sha256
        ).digest()
        if not hmac.compare_digest(supplied_signature, expected_signature):
            raise ValueError("firma incorrecta")
        payload_bytes = base64.urlsafe_b64decode(payload_part + "=" * (-len(payload_part) % 4))
        claims = json.loads(payload_bytes.decode("utf-8"))
        if not isinstance(claims, dict):
            raise ValueError("contenido incorrecto")
        now_timestamp = int(datetime.now(timezone.utc).timestamp())
        issued_at = int(claims.get("iat", 0))
        expires_at = int(claims.get("exp", 0))
        if issued_at > now_timestamp + 60 or expires_at <= now_timestamp:
            raise ValueError("sesión caducada")
    except (ValueError, TypeError, KeyError, binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sesión no válida") from exc
    if claims.get("sub") != "cit-admin" or claims.get("role") != "admin" or not claims.get("csrf"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sesión no válida")
    return claims


def require_admin(request: Request, settings: SecuritySettings) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Autenticación requerida")
    return decode_admin_session(token, settings)


def require_csrf(request: Request, claims: dict) -> None:
    supplied = request.headers.get("X-CSRF-Token", "")
    expected = str(claims.get("csrf", ""))
    if not supplied or not secrets.compare_digest(supplied, expected):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Protección CSRF no válida")


class SlidingWindowRateLimiter:
    """Limitador en memoria. En varios procesos debe complementarse en el proxy."""

    def __init__(self) -> None:
        self._events: dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def enforce(self, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            events = self._events[key]
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Demasiados intentos. Vuelve a intentarlo más tarde.",
                    headers={"Retry-After": str(window_seconds)},
                )
            events.append(now)


def client_key(request: Request) -> str:
    # No se confía en X-Forwarded-For para impedir que el cliente eluda el límite.
    return request.client.host if request.client else "unknown"


def clean_text(value: object, *, max_length: int = MAX_CELL_TEXT) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if text.lower() == "nan":
        return ""
    text = _CONTROL_CHARS.sub("", text)
    if len(text) > max_length:
        raise HTTPException(status_code=400, detail="Una celda supera la longitud permitida")
    return text


def safe_filename(filename: str | None) -> str:
    name = Path(filename or "datos.xlsx").name
    cleaned = _SAFE_FILENAME.sub("_", name).strip(" .")
    return cleaned[:180] or "datos.xlsx"


async def read_limited_upload(upload: UploadFile, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
    filename = safe_filename(upload.filename)
    if Path(filename).suffix.lower() != ".xlsx":
        raise HTTPException(status_code=400, detail="Solo se permiten archivos .xlsx sin macros")
    allowed_types = {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/octet-stream",
        "application/zip",
        "",
    }
    if (upload.content_type or "").lower() not in allowed_types:
        raise HTTPException(status_code=400, detail="El tipo de archivo no es un Excel .xlsx válido")

    chunks: list[bytes] = []
    size = 0
    while True:
        chunk = await upload.read(64 * 1024)
        if not chunk:
            break
        size += len(chunk)
        if size > max_bytes:
            raise HTTPException(status_code=413, detail="El archivo supera el límite de 8 MB")
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data.startswith(b"PK"):
        raise HTTPException(status_code=400, detail="El archivo no tiene una estructura .xlsx válida")
    await asyncio.to_thread(validate_xlsx, data)
    return data


def _has_forbidden_archive_path(name: str) -> bool:
    normalized = name.replace("\\", "/").lower()
    return (
        normalized.endswith("vbaproject.bin")
        or normalized.startswith("xl/externallinks/")
        or normalized.startswith("xl/embeddings/")
        or normalized.startswith("customxml/")
    )


def validate_xlsx(data: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ARCHIVE_ENTRIES:
                raise HTTPException(status_code=400, detail="El Excel contiene demasiados archivos internos")
            total_uncompressed = sum(info.file_size for info in infos)
            if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
                raise HTTPException(status_code=400, detail="El Excel se expande por encima del límite permitido")
            for info in infos:
                if info.flag_bits & 0x1:
                    raise HTTPException(status_code=400, detail="No se permiten Excel cifrados")
                if _has_forbidden_archive_path(info.filename):
                    raise HTTPException(status_code=400, detail="No se permiten macros, vínculos externos ni objetos incrustados")
                if info.compress_size and info.file_size / info.compress_size > 150:
                    raise HTTPException(status_code=400, detail="El Excel presenta una compresión anómala")
    except zipfile.BadZipFile as exc:
        raise HTTPException(status_code=400, detail="El archivo .xlsx está dañado") from exc

    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
        try:
            if len(workbook.worksheets) > 20:
                raise HTTPException(status_code=400, detail="El Excel contiene demasiadas hojas")
            for sheet in workbook.worksheets:
                if sheet.max_row > MAX_EXCEL_ROWS + 1 or sheet.max_column > MAX_EXCEL_COLUMNS:
                    raise HTTPException(
                        status_code=400,
                        detail=f"La hoja '{clean_text(sheet.title, max_length=60)}' supera los límites de filas o columnas",
                    )
                for row in sheet.iter_rows():
                    for cell in row:
                        if cell.data_type == "f":
                            raise HTTPException(status_code=400, detail="No se permiten fórmulas en los Excel cargados")
                        if isinstance(cell.value, str):
                            clean_text(cell.value)
        finally:
            workbook.close()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail="No se pudo validar el contenido del Excel") from exc


def neutralize_excel_formula(value: object) -> object:
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def public_directory(entries: Iterable[dict], settings: SecuritySettings) -> list[dict]:
    if not settings.public_directory_enabled:
        return []
    allowed = set(settings.public_directory_fields)
    result = []
    for entry in entries:
        result.append({field: clean_text(entry.get(field, "")) for field in allowed})
    return result
