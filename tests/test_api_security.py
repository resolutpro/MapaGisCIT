import os
import tempfile
import unittest
import uuid
import io
import re
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import Workbook

from backend.security import hash_admin_password


DB_PATH = Path(tempfile.gettempdir()) / f"cit_mapper_security_{uuid.uuid4().hex}.db"
os.environ.update(
    {
        "APP_ENV": "test",
        "SESSION_SECRET": "integration-test-secret-" * 3,
        "ADMIN_PASSWORD_HASH": hash_admin_password("clave-integracion-segura"),
        "ALLOWED_HOSTS": "testserver",
        "ALLOWED_ORIGINS": "",
        "DATABASE_URL": f"sqlite:///{DB_PATH.as_posix()}",
        "DB_SSL_REQUIRE": "false",
        "PUBLIC_DIRECTORY_ENABLED": "false",
    }
)

from backend import main  # noqa: E402  (el entorno debe configurarse antes de importar)


class ApiSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(main.app)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        main.db_manager.engine.dispose()
        DB_PATH.unlink(missing_ok=True)

    def test_security_headers_and_closed_cors(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")
        self.assertIn("default-src 'none'", response.headers["content-security-policy"])
        preflight = self.client.options(
            "/api/admin/cits",
            headers={
                "Origin": "https://attacker.invalid",
                "Access-Control-Request-Method": "DELETE",
            },
        )
        self.assertNotIn("access-control-allow-origin", preflight.headers)
        self.assertEqual(
            self.client.get("/api/health", headers={"Host": "attacker.invalid"}).status_code,
            400,
        )

    def test_oversized_request_is_rejected_before_parsing(self):
        response = self.client.post(
            "/api/admin/login",
            content=b"{}",
            headers={"Content-Length": str(10 * 1024 * 1024)},
        )
        self.assertEqual(response.status_code, 413)

    def test_frontend_uses_nonce_and_has_no_inline_event_handlers(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        policy = response.headers["content-security-policy"]
        nonce_match = re.search(r"script-src 'self' 'nonce-([^']+)'", policy)
        self.assertIsNotNone(nonce_match)
        self.assertIn("script-src-attr 'none'", policy)
        self.assertIn(f'<script nonce="{nonce_match.group(1)}">', response.text)
        self.assertIsNone(re.search(r"\son(?:click|change|input|keydown|load)=", response.text))

    def test_legal_pages_are_served_by_the_frontend(self):
        pages = {
            "/aviso-legal": ('id="page-legal"', "Aviso legal"),
            "/privacidad": ('id="page-privacy"', "Política de privacidad"),
            "/cookies": ('id="page-cookies"', "Política de cookies"),
        }
        for path, expected in pages.items():
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(expected[0], response.text)
                self.assertIn(expected[1], response.text)

    def test_admin_endpoints_require_session_and_csrf(self):
        self.assertEqual(self.client.get("/api/admin/cits").status_code, 401)
        login = self.client.post("/api/admin/login", json={"code": "clave-integracion-segura"})
        self.assertEqual(login.status_code, 200)
        self.assertIn("HttpOnly", login.headers["set-cookie"])
        self.assertIn("SameSite=strict", login.headers["set-cookie"])
        csrf = login.json()["csrf_token"]
        self.assertEqual(self.client.get("/api/admin/cits").status_code, 200)
        self.assertEqual(self.client.delete("/api/admin/cit/inexistente").status_code, 403)
        allowed = self.client.delete(
            "/api/admin/cit/inexistente", headers={"X-CSRF-Token": csrf}
        )
        self.assertEqual(allowed.status_code, 200)

    def test_bad_password_and_private_directory(self):
        fresh_client = TestClient(main.app)
        try:
            self.assertEqual(
                fresh_client.post("/api/admin/login", json={"code": "incorrecta"}).status_code,
                401,
            )
            directory = fresh_client.get("/api/directorio")
            self.assertEqual(directory.status_code, 200)
            self.assertEqual(directory.json(), {"entradas": [], "public": False})
        finally:
            fresh_client.close()

    def test_formula_upload_is_rejected_before_processing(self):
        login = self.client.post("/api/admin/login", json={"code": "clave-integracion-segura"})
        csrf = login.json()["csrf_token"]
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["Municipio", "Sede"])
        sheet.append(["=HYPERLINK(\"https://invalid.example\")", "Madrid"])
        buffer = io.BytesIO()
        workbook.save(buffer)
        workbook.close()
        response = self.client.post(
            "/api/admin/upload-cit",
            headers={"X-CSRF-Token": csrf},
            files={
                "file": (
                    "CIT prueba.xlsx",
                    buffer.getvalue(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        self.assertEqual(response.status_code, 400)

    def test_geocoding_cache_is_persistent_in_database(self):
        self.assertTrue(main.db_manager.save_coordinates("Madrid, España", (40.4168, -3.7038)))
        self.assertEqual(
            main.db_manager.get_coordinates("MADRID, ESPAÑA"),
            (40.4168, -3.7038),
        )

    def test_folium_dependencies_receive_subresource_integrity(self):
        raw_html = main.map_builder.create_map([]).get_root().render()
        secured_html = main._add_map_subresource_integrity(raw_html)
        self.assertEqual(secured_html.count('integrity="sha384-'), 13)
        self.assertEqual(secured_html.count('crossorigin="anonymous"'), 13)


if __name__ == "__main__":
    unittest.main()
