import io
import os
import unittest
from dataclasses import replace
from unittest.mock import patch

from fastapi import HTTPException
from openpyxl import Workbook

from backend.security import (
    SecuritySettings,
    create_admin_session,
    decode_admin_session,
    hash_admin_password,
    load_settings,
    neutralize_excel_formula,
    public_directory,
    require_csrf,
    validate_xlsx,
    verify_admin_password,
)


def settings() -> SecuritySettings:
    return SecuritySettings(
        environment="test",
        session_secret="s" * 64,
        admin_password=None,
        admin_password_hash=hash_admin_password("una-clave-muy-segura"),
        session_minutes=30,
        allowed_origins=(),
        allowed_hosts=("testserver",),
        public_directory_enabled=False,
        public_directory_fields=("territorio", "nombre_cit"),
        enforce_db_tls=False,
        privacy_policy_url="#",
        cookie_policy_url="#",
        legal_notice_url="#",
    )


def workbook_bytes(value="Madrid") -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Municipio"])
    sheet.append([value])
    buffer = io.BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()


class SecurityTests(unittest.TestCase):
    def test_password_hash_and_constant_time_verification(self):
        config = settings()
        self.assertTrue(verify_admin_password("una-clave-muy-segura", config))
        self.assertFalse(verify_admin_password("incorrecta", config))

    def test_password_hash_accepts_six_characters_only_as_minimum(self):
        encoded = hash_admin_password("aB3!x9")
        self.assertTrue(encoded.startswith("pbkdf2_sha256$"))
        with self.assertRaises(ValueError):
            hash_admin_password("aB3!x")

    def test_signed_session_and_tamper_detection(self):
        config = settings()
        token, csrf, _ = create_admin_session(config)
        claims = decode_admin_session(token, config)
        self.assertEqual(claims["csrf"], csrf)
        with self.assertRaises(HTTPException):
            decode_admin_session(token + "x", config)
        with self.assertRaises(HTTPException):
            decode_admin_session("%%%no-es-un-token%%%", config)

    def test_production_rejects_plaintext_admin_password(self):
        production_environment = {
            "APP_ENV": "production",
            "SESSION_SECRET": "x" * 64,
            "ADMIN_PASSWORD": "texto-claro-no-permitido",
            "ALLOWED_HOSTS": "example.org",
            "PRIVACY_POLICY_URL": "https://example.org/privacidad",
            "COOKIE_POLICY_URL": "https://example.org/cookies",
            "LEGAL_NOTICE_URL": "https://example.org/legal",
        }
        with patch.dict(os.environ, production_environment, clear=True):
            with self.assertRaises(RuntimeError):
                load_settings()

    def test_csrf_header_is_required(self):
        request = type("Request", (), {"headers": {"X-CSRF-Token": "correcto"}})()
        require_csrf(request, {"csrf": "correcto"})
        request.headers["X-CSRF-Token"] = "incorrecto"
        with self.assertRaises(HTTPException):
            require_csrf(request, {"csrf": "correcto"})

    def test_valid_xlsx_is_accepted(self):
        validate_xlsx(workbook_bytes())

    def test_formulas_are_rejected(self):
        with self.assertRaises(HTTPException):
            validate_xlsx(workbook_bytes("=HYPERLINK(\"https://invalid.example\")"))

    def test_exported_formulas_are_neutralized(self):
        self.assertEqual(neutralize_excel_formula("=1+1"), "'=1+1")
        self.assertEqual(neutralize_excel_formula("texto"), "texto")

    def test_directory_is_closed_and_minimized(self):
        config = settings()
        entry = {"territorio": "Norte", "nombre_cit": "CIT Uno", "persona_contacto": "Privado"}
        self.assertEqual(public_directory([entry], config), [])
        opened = replace(config, public_directory_enabled=True)
        self.assertEqual(
            public_directory([entry], opened),
            [{"territorio": "Norte", "nombre_cit": "CIT Uno"}],
        )


if __name__ == "__main__":
    unittest.main()
