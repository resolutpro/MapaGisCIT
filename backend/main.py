import asyncio
import io
import logging
import os
import re
import secrets
import sys
import uuid
from html import escape as html_escape
from pathlib import Path
from typing import Dict, Literal, Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pandas as pd
import uvicorn
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, SecretStr

from modules.database_manager import DatabaseManager
from modules.excel_processor import ExcelProcessor
from modules.geocoding_service import GeocodingService
from modules.influence_calculator import InfluenceCalculator
from modules.map_builder import MapBuilder
try:
    from .security import (
        MAX_EXCEL_ROWS,
        SESSION_COOKIE,
        SlidingWindowRateLimiter,
        clean_text,
        client_key,
        create_admin_session,
        load_settings,
        neutralize_excel_formula,
        public_directory,
        read_limited_upload,
        require_admin,
        require_csrf,
        safe_filename,
        verify_admin_password,
    )
except ImportError:  # Compatibilidad con `cd backend && uvicorn main:app`.
    from security import (
    MAX_EXCEL_ROWS,
    SESSION_COOKIE,
    SlidingWindowRateLimiter,
    clean_text,
    client_key,
    create_admin_session,
    load_settings,
    neutralize_excel_formula,
    public_directory,
    read_limited_upload,
    require_admin,
    require_csrf,
    safe_filename,
    verify_admin_password,
    )


logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
LOGGER = logging.getLogger("cit_mapper.api")
SETTINGS = load_settings()

app = FastAPI(
    title="CIT Mapper API",
    version="3.0.0",
    docs_url=None if SETTINGS.production else "/docs",
    redoc_url=None if SETTINGS.production else "/redoc",
    openapi_url=None if SETTINGS.production else "/openapi.json",
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(SETTINGS.allowed_hosts))
if SETTINGS.allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(SETTINGS.allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID"],
        max_age=600,
    )

RATE_LIMITER = SlidingWindowRateLimiter()
CIT_UPLOAD_LOCK = asyncio.Lock()
db_manager = DatabaseManager()
excel_processor = ExcelProcessor()
geocoding_service = GeocodingService(db_manager)
influence_calculator = InfluenceCalculator()
map_builder = MapBuilder()
_map_cache: Dict[str, str] = {}
MAX_HTTP_BODY_BYTES = 9 * 1024 * 1024

MAP_ASSET_INTEGRITY = {
    "https://cdn.jsdelivr.net/npm/leaflet@1.9.3/dist/leaflet.js": "sha384-okbbMvvx/qfQkmiQKfd5VifbKZ/W8p1qIsWvE1ROPUfHWsDcC8/BnHohF7vPg2T6",
    "https://code.jquery.com/jquery-3.7.1.min.js": "sha384-1H217gwSVyLSIfaLxHbE7dRb3v4mYCKbpQvzx0cegeju1MVsGrX5xXxAvs/HgeFs",
    "https://cdn.jsdelivr.net/npm/bootstrap@5.2.2/dist/js/bootstrap.bundle.min.js": "sha384-OERcA2EqjJCMA+/3y+gxIOqMEjwtxJY7qPCqsdltbNJuaOe923+mo//f6V8Qbsw3",
    "https://cdnjs.cloudflare.com/ajax/libs/Leaflet.awesome-markers/2.0.2/leaflet.awesome-markers.js": "sha384-p96PkhiqMxDcor51hgckjZOJvsNNKl4Uy25L8da4p+suI14Ftn3sOuFs+IPN4vFm",
    "https://cdn.jsdelivr.net/npm/leaflet@1.9.3/dist/leaflet.css": "sha384-o/2yZuJZWGJ4s/adjxVW71R+EO/LyCwdQfP5UWSgX/w87iiTXuvDZaejd3TsN7mf",
    "https://cdn.jsdelivr.net/npm/bootstrap@5.2.2/dist/css/bootstrap.min.css": "sha384-Zenh87qX5JnK2Jl0vWa8Ck2rdkQ2Bzep5IDxbcnCeuOxjzrPF/et3URy9Bv1WTRi",
    "https://netdna.bootstrapcdn.com/bootstrap/3.0.0/css/bootstrap-glyphicons.css": "sha384-f+5ueJUSVTts5w31cpiAeriD3134eXSnL//1cJCcmTPkyO6v7j98iJKup9dv6+fg",
    "https://cdn.jsdelivr.net/npm/@fortawesome/fontawesome-free@6.2.0/css/all.min.css": "sha384-SOnAn/m2fVJCwnbEYgD4xzrPtvsXdElhOVvR8ND1YjB5nhGNwwf7nBQlhfAwHAZC",
    "https://cdnjs.cloudflare.com/ajax/libs/Leaflet.awesome-markers/2.0.2/leaflet.awesome-markers.css": "sha384-AHhmp36MxTYxqK8q9BF7ifcAjDEpcCT+OOmZrBb8vBP6At1I/htDyRK/M8wgzuqx",
    "https://cdn.jsdelivr.net/gh/python-visualization/folium/folium/templates/leaflet.awesome.rotate.min.css": "sha384-BTIWC/F2/I+C/O+ojS/83R360V1iJjuVMMx7RKE9ngqKkXUNVbWv/izbGgjTgbuA",
    "https://cdnjs.cloudflare.com/ajax/libs/leaflet.markercluster/1.1.0/leaflet.markercluster.js": "sha384-d3fZjp9NKg6g+z82JfePUaUc/O3DiJNfYUQh1lQ/+pV1TocwxX0ZU/+jVHjJ9dSU",
    "https://cdnjs.cloudflare.com/ajax/libs/leaflet.markercluster/1.1.0/MarkerCluster.css": "sha384-lPzjPsFQL6te2x+VxmV6q1DpRxpRk0tmnl2cpwAO5y04ESyc752tnEWPKDfl1olr",
    "https://cdnjs.cloudflare.com/ajax/libs/leaflet.markercluster/1.1.0/MarkerCluster.Default.css": "sha384-5kMSQJ6S4Qj5i09mtMNrWpSi8iXw230pKU76xTmrpezGnNJQzj0NzXjQLLg+jE7k",
}

ROOT = Path(__file__).parent.parent
FRONTEND_HTML = ROOT / "frontend" / "public" / "index.html"
LOGO_PATH = ROOT / "attached_assets" / "REDCIT_H_POS_COMP_RGB_versión digital (2) (2)_1760513937741.png"


class LoginPayload(BaseModel):
    code: SecretStr


def _admin_session(request: Request) -> dict:
    return require_admin(request, SETTINGS)


def _admin_write(request: Request, claims: dict = Depends(_admin_session)) -> dict:
    require_csrf(request, claims)
    RATE_LIMITER.enforce(f"admin-write:{client_key(request)}", limit=30, window_seconds=60)
    return claims


def _audit(request: Request, event: str, outcome: str, **fields: object) -> None:
    safe_fields = " ".join(f"{key}={value}" for key, value in fields.items())
    LOGGER.info(
        "audit event=%s outcome=%s request_id=%s client=%s %s",
        event,
        outcome,
        getattr(request.state, "request_id", "unknown"),
        client_key(request),
        safe_fields,
    )


def _content_security_policy(path: str, nonce: str) -> str:
    if path == "/map":
        return (
            "default-src 'none'; base-uri 'self'; object-src 'none'; frame-ancestors 'self'; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://code.jquery.com "
            "https://cdnjs.cloudflare.com; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com "
            "https://netdna.bootstrapcdn.com; "
            "font-src 'self' data: https://cdn.jsdelivr.net https://cdnjs.cloudflare.com "
            "https://netdna.bootstrapcdn.com; "
            "img-src 'self' data: https://cdn.jsdelivr.net https://cdnjs.cloudflare.com "
            "https://tile.openstreetmap.org; connect-src 'self'"
        )
    if path.startswith("/api/"):
        return "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
    return (
        "default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'self'; "
        f"script-src 'self' 'nonce-{nonce}'; script-src-attr 'none'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-src 'self'; form-action 'self'"
    )


@app.middleware("http")
async def security_and_logging_middleware(request: Request, call_next):
    request.state.request_id = uuid.uuid4().hex
    request.state.csp_nonce = secrets.token_urlsafe(24)
    response = None
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > MAX_HTTP_BODY_BYTES:
                response = JSONResponse(status_code=413, content={"detail": "Petición demasiado grande"})
        except ValueError:
            response = JSONResponse(status_code=400, content={"detail": "Content-Length no válido"})
    if response is None:
        try:
            response = await call_next(request)
        except Exception:
            LOGGER.exception(
                "unhandled_error request_id=%s method=%s path=%s",
                request.state.request_id,
                request.method,
                request.url.path,
            )
            response = JSONResponse(
                status_code=500,
                content={"detail": "Error interno", "request_id": request.state.request_id},
            )

    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    response.headers["Referrer-Policy"] = (
        "strict-origin-when-cross-origin" if request.url.path == "/map" else "no-referrer"
    )
    response.headers["Permissions-Policy"] = (
        "accelerometer=(), camera=(), geolocation=(), gyroscope=(), microphone=(), "
        "payment=(), usb=(), interest-cohort=()"
    )
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = _content_security_policy(
        request.url.path, request.state.csp_nonce
    )
    if SETTINGS.production:
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
    if request.url.path.startswith("/api/admin") or request.url.path == "/api/directorio":
        response.headers["Cache-Control"] = "no-store, private"
    return response


def _get_map_html(cit_filter: Optional[str] = None, tipo_filter: Optional[str] = None) -> str:
    timestamp = db_manager.get_last_update_timestamp()
    key = f"{timestamp}|{cit_filter or ''}|{tipo_filter or ''}"
    if key in _map_cache:
        return _map_cache[key]
    data = db_manager.get_active_cit_data()
    if cit_filter and cit_filter != "__all__":
        data = [item for item in data if item.get("nombre_cit", "") == cit_filter]
    if tipo_filter:
        data = [
            item for item in data
            if (item.get("tipo_acuerdo") or "convenio").lower() == tipo_filter
        ]
    if not data:
        return (
            "<html><body style='margin:0;height:100%;display:flex;align-items:center;"
            "justify-content:center;font-family:sans-serif;color:#6B7280;background:#F9FAFB;'>"
            "<div style='text-align:center;'><p style='font-size:1.1rem;'>No hay datos CIT cargados todavía.</p>"
            "</div></body></html>"
        )
    html = _add_map_subresource_integrity(map_builder.create_map(data).get_root().render())
    if (not cit_filter or cit_filter == "__all__") and not tipo_filter:
        _map_cache.clear()
    _map_cache[key] = html
    return html


def _add_map_subresource_integrity(html: str) -> str:
    """Añade SRI a todos los scripts y estilos CDN emitidos por Folium."""
    external_assets = set(
        re.findall(r'<script[^>]+src="(https://[^"]+)"', html)
        + re.findall(r'<link[^>]+href="(https://[^"]+)"', html)
    )
    unknown_assets = external_assets - MAP_ASSET_INTEGRITY.keys()
    if unknown_assets:
        raise RuntimeError(f"Folium emitió dependencias externas sin SRI: {sorted(unknown_assets)}")
    for url in external_assets:
        integrity = MAP_ASSET_INTEGRITY[url]
        html = html.replace(
            f'src="{url}"',
            f'src="{url}" integrity="{integrity}" crossorigin="anonymous"',
        ).replace(
            f'href="{url}"',
            f'href="{url}" integrity="{integrity}" crossorigin="anonymous"',
        )
    return html


def _clean_nested_strings(value: object) -> object:
    if isinstance(value, dict):
        return {clean_text(key, max_length=100): _clean_nested_strings(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_clean_nested_strings(item) for item in value]
    if isinstance(value, str):
        return clean_text(value)
    return value


def _process_cit_upload(
    contents: bytes,
    original_filename: str,
    filtrar_radio: bool,
    radio_km: float,
    tipo_acuerdo: str,
) -> dict:
    """Trabajo intensivo ejecutado fuera del bucle HTTP."""

    class _ValidatedExcel(io.BytesIO):
        def __init__(self, data: bytes, name: str):
            super().__init__(data)
            self.name = name

    excel_data = excel_processor.process_file(_ValidatedExcel(contents, original_filename))
    if not excel_data:
        raise HTTPException(status_code=400, detail="No se pudo procesar el Excel. Comprueba la columna de municipio.")
    excel_data = _clean_nested_strings(excel_data)
    if len(excel_data.get("municipios", [])) > MAX_EXCEL_ROWS:
        raise HTTPException(status_code=400, detail="El Excel contiene demasiados municipios")
    if not excel_data.get("sede_info", {}).get("sedes"):
        raise HTTPException(status_code=400, detail="El Excel no contiene una sede válida")

    municipalities = []
    for municipality in excel_data["municipios"]:
        name = clean_text(municipality.get("nombre"), max_length=255)
        if not name:
            continue
        coordinates = geocoding_service.geocode_location(name)
        if coordinates:
            municipality["coordenadas"] = coordinates
        municipalities.append(municipality)

    sites = []
    for site in excel_data["sede_info"]["sedes"]:
        name = clean_text(site.get("nombre"), max_length=255)
        if not name:
            continue
        coordinates = geocoding_service.geocode_location(name)
        if coordinates:
            site["coordenadas"] = coordinates
        sites.append(site)
    if not sites:
        raise HTTPException(status_code=400, detail="No se encontró ninguna sede válida")

    radius = radio_km if filtrar_radio else None
    municipalities_with_area = influence_calculator.calcular_influencia(
        municipalities, sites, radio_km=radius
    )
    cit_name = clean_text(excel_data["sede_info"]["cit_principal"], max_length=255)
    db_manager.save_cit_data(
        nombre_cit=cit_name,
        archivo_original=original_filename,
        sedes_data=sites,
        municipios_data=municipalities_with_area,
        radio_influencia=radio_km,
        tipo_acuerdo=tipo_acuerdo,
    )
    return {
        "success": True,
        "nombre_cit": cit_name,
        "municipios_incluidos": len(municipalities_with_area),
        "sedes": len(sites),
    }


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/stats")
async def get_stats():
    try:
        stats = db_manager.get_database_stats()
        directory_count = db_manager.count_directorio() if SETTINGS.public_directory_enabled else 0
        territory_count = db_manager.count_territorios() if SETTINGS.public_directory_enabled else 0
        last_update = db_manager.get_last_update_timestamp()
        return {
            "cit_activos": stats["cit_activos"],
            "total_sedes": stats["total_sedes_activas"],
            "total_municipios": stats["total_municipios_activos"],
            "porcentaje_geocodificado": round(stats["porcentaje_geocodificado"], 1),
            "entradas_directorio": directory_count,
            "total_territorios": territory_count,
            "ultima_actualizacion": last_update if last_update != "no_data" else None,
            "cit_convenio": stats.get("cit_convenio", 0),
            "cit_protocolo": stats.get("cit_protocolo", 0),
            "sedes_convenio": stats.get("sedes_convenio", 0),
            "sedes_protocolo": stats.get("sedes_protocolo", 0),
            "municipios_convenio": stats.get("municipios_convenio", 0),
            "municipios_protocolo": stats.get("municipios_protocolo", 0),
        }
    except Exception:
        LOGGER.exception("stats_error")
        raise HTTPException(status_code=503, detail="Estadísticas no disponibles")


@app.get("/api/cits")
async def get_cits():
    try:
        result = []
        gradients = [
            "linear-gradient(135deg,#667eea,#764ba2)",
            "linear-gradient(135deg,#f093fb,#f5576c)",
            "linear-gradient(135deg,#4facfe,#00f2fe)",
            "linear-gradient(135deg,#43e97b,#38f9d7)",
            "linear-gradient(135deg,#fa709a,#fee140)",
            "linear-gradient(135deg,#a18cd1,#fbc2eb)",
            "linear-gradient(135deg,#fccb90,#d57eeb)",
        ]
        for index, cit in enumerate(db_manager.get_active_cit_data()):
            municipalities = [item for item in cit.get("municipios", []) if item.get("en_area_influencia")]
            population = sum(max(0, int(item.get("poblacion", 0) or 0)) for item in municipalities)
            result.append({
                "id": cit["id"],
                "nombre": clean_text(cit["nombre_cit"], max_length=255),
                "sedes": len(cit.get("sedes", [])),
                "municipios": len(municipalities),
                "poblacion": population,
                "fecha_carga": cit.get("fecha_carga", ""),
                "tipo_acuerdo": cit.get("tipo_acuerdo", "convenio"),
                "gradient": gradients[index % len(gradients)],
                "municipios_detalle": _clean_nested_strings(municipalities[:5]),
            })
        return {"cits": result}
    except Exception:
        LOGGER.exception("cits_error")
        raise HTTPException(status_code=503, detail="Datos CIT no disponibles")


@app.get("/api/directorio")
async def get_directorio():
    if not SETTINGS.public_directory_enabled:
        return {"entradas": [], "public": False}
    try:
        return {"entradas": public_directory(db_manager.get_directorio(), SETTINGS), "public": True}
    except Exception:
        LOGGER.exception("directory_error")
        raise HTTPException(status_code=503, detail="Directorio no disponible")


@app.get("/api/cit-names")
async def get_cit_names():
    try:
        names = sorted({clean_text(item.get("nombre_cit", ""), max_length=255) for item in db_manager.get_active_cit_data()} - {""})
        return {"names": names}
    except Exception:
        LOGGER.exception("cit_names_error")
        raise HTTPException(status_code=503, detail="Lista de CIT no disponible")


@app.get("/map", response_class=HTMLResponse)
async def serve_map(
    cit: Optional[str] = Query(default=None, max_length=255),
    tipo: Optional[Literal["convenio", "protocolo"]] = Query(default=None),
):
    try:
        return HTMLResponse(
            content=_get_map_html(
                clean_text(cit, max_length=255) if cit else None,
                tipo,
            )
        )
    except Exception:
        LOGGER.exception("map_error")
        return HTMLResponse("<html><body>Mapa no disponible temporalmente.</body></html>", status_code=503)


@app.post("/api/admin/login")
async def admin_login(payload: LoginPayload, request: Request):
    RATE_LIMITER.enforce("login:global", limit=100, window_seconds=900)
    RATE_LIMITER.enforce(f"login:{client_key(request)}", limit=5, window_seconds=900)
    if not verify_admin_password(payload.code.get_secret_value(), SETTINGS):
        await asyncio.sleep(0.35)
        _audit(request, "admin_login", "denied")
        raise HTTPException(status_code=401, detail="Credenciales no válidas")
    token, csrf_token, max_age = create_admin_session(SETTINGS)
    response = JSONResponse({"success": True, "csrf_token": csrf_token, "expires_in": max_age})
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=max_age,
        secure=SETTINGS.production,
        httponly=True,
        samesite="strict",
        path="/api/admin",
    )
    _audit(request, "admin_login", "success")
    return response


@app.get("/api/admin/session")
async def admin_session_status(claims: dict = Depends(_admin_session)):
    return {"authenticated": True, "csrf_token": claims["csrf"]}


@app.post("/api/admin/logout")
async def admin_logout(request: Request, claims: dict = Depends(_admin_write)):
    del claims
    response = JSONResponse({"success": True})
    response.headers["Clear-Site-Data"] = '"cache", "cookies", "storage"'
    response.delete_cookie(
        SESSION_COOKIE,
        path="/api/admin",
        secure=SETTINGS.production,
        httponly=True,
        samesite="strict",
    )
    _audit(request, "admin_logout", "success")
    return response


@app.get("/api/admin/cits")
async def admin_cits(claims: dict = Depends(_admin_session)):
    del claims
    try:
        return {"nombres": [clean_text(name, max_length=255) for name in db_manager.get_cit_names()]}
    except Exception:
        LOGGER.exception("admin_cits_error")
        raise HTTPException(status_code=503, detail="Datos no disponibles")


@app.get("/api/admin/download-cit/{nombre}")
async def download_cit_excel(nombre: str, request: Request, claims: dict = Depends(_admin_session)):
    del claims
    cit_name = clean_text(nombre, max_length=255)
    try:
        cit = next((item for item in db_manager.get_active_cit_data() if item.get("nombre_cit") == cit_name), None)
        if not cit:
            raise HTTPException(status_code=404, detail="CIT no encontrado")
        municipality_rows = []
        for item in cit.get("municipios", []) or []:
            coordinates = item.get("coordenadas") or [None, None]
            municipality_rows.append({
                "Municipio": neutralize_excel_formula(item.get("nombre", "")),
                "Provincia": neutralize_excel_formula(item.get("provincia", "")),
                "Poblacion": neutralize_excel_formula(item.get("poblacion", "")),
                "Tiempo viaje (min)": neutralize_excel_formula(item.get("tiempo_viaje", "")),
                "En area de influencia": "Si" if item.get("en_area_influencia") else "No",
                "Sede mas cercana": neutralize_excel_formula(item.get("sede_mas_cercana", "")),
                "Distancia (km)": neutralize_excel_formula(item.get("distancia_km", "")),
                "Latitud": neutralize_excel_formula(coordinates[0]) if coordinates else None,
                "Longitud": neutralize_excel_formula(coordinates[1]) if coordinates else None,
                "Nombre CIT": neutralize_excel_formula(cit.get("nombre_cit", "")),
            })
        site_rows = []
        for item in cit.get("sedes", []) or []:
            coordinates = item.get("coordenadas") or [None, None]
            site_rows.append({
                "Sede": neutralize_excel_formula(item.get("nombre", "")),
                "Tipo": neutralize_excel_formula(item.get("tipo", "")),
                "Latitud": neutralize_excel_formula(coordinates[0]) if coordinates else None,
                "Longitud": neutralize_excel_formula(coordinates[1]) if coordinates else None,
                "Nombre CIT": neutralize_excel_formula(cit.get("nombre_cit", "")),
            })
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            pd.DataFrame(municipality_rows).to_excel(writer, sheet_name="Municipios", index=False)
            pd.DataFrame(site_rows).to_excel(writer, sheet_name="Sedes", index=False)
        buffer.seek(0)
        filename = safe_filename(f"CIT_{cit_name}.xlsx").replace(" ", "_")
        _audit(request, "download_cit", "success", cit_id=cit.get("id"))
        return StreamingResponse(
            buffer,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except HTTPException:
        raise
    except Exception:
        LOGGER.exception("download_cit_error")
        raise HTTPException(status_code=500, detail="No se pudo generar el Excel")


@app.delete("/api/admin/cit/{nombre}")
async def admin_delete_cit(nombre: str, request: Request, claims: dict = Depends(_admin_write)):
    del claims
    try:
        deleted = db_manager.delete_cit_by_name(clean_text(nombre, max_length=255))
        _map_cache.clear()
        _audit(request, "delete_cit", "success", records=deleted)
        return {"success": True, "eliminados": deleted}
    except Exception:
        LOGGER.exception("delete_cit_error")
        _audit(request, "delete_cit", "error")
        raise HTTPException(status_code=500, detail="No se pudo eliminar el CIT")


@app.post("/api/admin/upload-directorio")
async def upload_directorio(
    request: Request,
    file: UploadFile = File(...),
    claims: dict = Depends(_admin_write),
):
    del claims
    RATE_LIMITER.enforce(f"upload:{client_key(request)}", limit=10, window_seconds=3600)
    try:
        contents = await read_limited_upload(file)
        dataframe = await asyncio.to_thread(
            pd.read_excel, io.BytesIO(contents), engine="openpyxl", dtype=object
        )
        if len(dataframe.index) > MAX_EXCEL_ROWS:
            raise HTTPException(status_code=400, detail="El directorio contiene demasiadas filas")
        column_map = {
            "Territorio": "territorio",
            "Nombre CIT": "nombre_cit",
            "Dirección postal": "direccion_postal",
            "Persona de contacto": "persona_contacto",
            "Correo de contacto": "correo_contacto",
            "Teléfono de la oficina ": "telefono",
            "Teléfono de la oficina": "telefono",
        }
        dataframe = dataframe.rename(columns={key: value for key, value in column_map.items() if key in dataframe.columns})
        required = ["territorio", "nombre_cit", "correo_contacto"]
        missing = [column for column in required if column not in dataframe.columns]
        if missing:
            raise HTTPException(status_code=400, detail=f"Faltan columnas obligatorias: {', '.join(missing)}")
        entries = []
        for _, row in dataframe.iterrows():
            entry = {
                "territorio": clean_text(row.get("territorio")),
                "nombre_cit": clean_text(row.get("nombre_cit")),
                "direccion_postal": clean_text(row.get("direccion_postal")),
                "persona_contacto": clean_text(row.get("persona_contacto")),
                "correo_contacto": clean_text(row.get("correo_contacto")),
                "telefono": clean_text(row.get("telefono"), max_length=255),
            }
            if entry["territorio"] and entry["nombre_cit"]:
                entries.append(entry)
        if not entries:
            raise HTTPException(status_code=400, detail="El Excel no contiene entradas válidas")
        total = await asyncio.to_thread(db_manager.save_directorio, entries)
        _audit(request, "upload_directory", "success", rows=total)
        return {"success": True, "total": total}
    except HTTPException:
        _audit(request, "upload_directory", "denied")
        raise
    except Exception:
        LOGGER.exception("upload_directory_error")
        _audit(request, "upload_directory", "error")
        raise HTTPException(status_code=500, detail="No se pudo procesar el directorio")
    finally:
        await file.close()


@app.post("/api/admin/upload-cit")
async def upload_cit(
    request: Request,
    file: UploadFile = File(...),
    filtrar_radio: bool = Form(True),
    radio_km: float = Form(30.0, ge=1.0, le=200.0),
    tipo_acuerdo: Literal["convenio", "protocolo"] = Form("convenio"),
    claims: dict = Depends(_admin_write),
):
    del claims
    RATE_LIMITER.enforce(f"upload:{client_key(request)}", limit=10, window_seconds=3600)
    original_filename = safe_filename(file.filename)
    try:
        contents = await read_limited_upload(file)
        if CIT_UPLOAD_LOCK.locked():
            raise HTTPException(status_code=409, detail="Ya hay una carga CIT en proceso")
        async with CIT_UPLOAD_LOCK:
            result = await asyncio.to_thread(
                _process_cit_upload,
                contents,
                original_filename,
                filtrar_radio,
                radio_km,
                tipo_acuerdo,
            )
        _map_cache.clear()
        _audit(
            request,
            "upload_cit",
            "success",
            municipalities=result["municipios_incluidos"],
            sites=result["sedes"],
        )
        return result
    except HTTPException:
        _audit(request, "upload_cit", "denied")
        raise
    except Exception:
        LOGGER.exception("upload_cit_error")
        _audit(request, "upload_cit", "error")
        raise HTTPException(status_code=500, detail="No se pudo procesar el Excel")
    finally:
        await file.close()


@app.get("/_assets/logo.png")
async def serve_logo():
    if LOGO_PATH.exists():
        return FileResponse(str(LOGO_PATH), media_type="image/png")
    raise HTTPException(status_code=404, detail="Recurso no encontrado")


@app.get("/{full_path:path}", response_class=HTMLResponse)
async def serve_frontend(request: Request, full_path: str):
    if full_path.startswith("api/") or full_path.startswith("_assets/"):
        raise HTTPException(status_code=404, detail="Ruta no encontrada")
    if FRONTEND_HTML.exists():
        frontend = FRONTEND_HTML.read_text(encoding="utf-8")
        frontend = (
            frontend.replace("{{PRIVACY_POLICY_URL}}", html_escape(SETTINGS.privacy_policy_url, quote=True))
            .replace("{{COOKIE_POLICY_URL}}", html_escape(SETTINGS.cookie_policy_url, quote=True))
            .replace("{{LEGAL_NOTICE_URL}}", html_escape(SETTINGS.legal_notice_url, quote=True))
        )
        frontend = frontend.replace(
            "<script>", f'<script nonce="{request.state.csp_nonce}">', 1
        )
        return HTMLResponse(
            content=frontend,
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "Expires": "0",
            },
        )
    return HTMLResponse(content="<h1>Frontend no disponible</h1>", status_code=404)


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=5000, reload=False)
