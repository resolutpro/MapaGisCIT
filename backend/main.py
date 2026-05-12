import os
import sys
import io
import types
import importlib
import tempfile
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional

# -- Mock streamlit before importing modules that use it --
mock_st = types.ModuleType("streamlit")
mock_st.error = lambda *a, **kw: None
mock_st.warning = lambda *a, **kw: None
mock_st.info = lambda *a, **kw: None
mock_st.success = lambda *a, **kw: None
mock_st.cache_data = lambda *a, **kw: (lambda f: f)
sys.modules.setdefault("streamlit", mock_st)

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse, StreamingResponse
import pandas as pd
import uvicorn

from modules.excel_processor import ExcelProcessor
from modules.geocoding_service import GeocodingService
from modules.influence_calculator import InfluenceCalculator
from modules.map_builder import MapBuilder
from modules.cache_manager import CacheManager
from modules.database_manager import DatabaseManager

app = FastAPI(title="CIT Mapper API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

cache_manager = CacheManager()
db_manager = DatabaseManager()
excel_processor = ExcelProcessor()
geocoding_service = GeocodingService(cache_manager)
influence_calculator = InfluenceCalculator()
map_builder = MapBuilder()

ADMIN_CODE = "CIT2025"
_map_cache: Dict[str, str] = {}

ROOT = Path(__file__).parent.parent
FRONTEND_HTML = ROOT / "frontend" / "public" / "index.html"
LOGO_PATH = ROOT / "attached_assets" / "REDCIT_H_POS_COMP_RGB_versión digital (2) (2)_1760513937741.png"
EXPORTS_DIR = ROOT / "exports"


def _get_map_html(cit_filter: Optional[str] = None) -> str:
    ts  = db_manager.get_last_update_timestamp()
    key = f"{ts}|{cit_filter or ''}"
    if key in _map_cache:
        return _map_cache[key]
    data = db_manager.get_active_cit_data()
    if cit_filter and cit_filter != "__all__":
        data = [d for d in data if d.get("nombre_cit", "") == cit_filter]
    if not data:
        return (
            "<html><body style='margin:0;height:100%;display:flex;align-items:center;"
            "justify-content:center;font-family:sans-serif;color:#6B7280;background:#F9FAFB;'>"
            "<div style='text-align:center;'><p style='font-size:1.1rem;'>No hay datos CIT cargados todavia.</p>"
            "<p style='font-size:.9rem;'>Sube un Excel desde el Panel Admin.</p></div></body></html>"
        )
    mapa = map_builder.create_map(data)
    EXPORTS_DIR.mkdir(exist_ok=True)
    safe = (cit_filter or "all").replace("/", "_").replace(" ", "_")[:40]
    path = str(EXPORTS_DIR / f"_map_{safe}.html")
    mapa.save(path)
    with open(path, "r", encoding="utf-8") as f:
        html = f.read()
    if not cit_filter or cit_filter == "__all__":
        _map_cache.clear()
    _map_cache[key] = html
    return html


# ── API endpoints ──────────────────────────────────────────────────────────────

@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/stats")
async def get_stats():
    try:
        s = db_manager.get_database_stats()
        directorio = db_manager.count_directorio()
        territorios = db_manager.count_territorios()
        ultima_actualizacion = db_manager.get_last_update_timestamp()
        return {
            "cit_activos": s["cit_activos"],
            "total_sedes": s["total_sedes_activas"],
            "total_municipios": s["total_municipios_activos"],
            "porcentaje_geocodificado": round(s["porcentaje_geocodificado"], 1),
            "entradas_directorio": directorio,
            "total_territorios": territorios,
            "ultima_actualizacion": ultima_actualizacion if ultima_actualizacion != "no_data" else None,
            "cit_convenio": s.get("cit_convenio", 0),
            "cit_protocolo": s.get("cit_protocolo", 0),
            "sedes_convenio": s.get("sedes_convenio", 0),
            "sedes_protocolo": s.get("sedes_protocolo", 0),
            "municipios_convenio": s.get("municipios_convenio", 0),
            "municipios_protocolo": s.get("municipios_protocolo", 0),
        }
    except Exception:
        return {"cit_activos": 0, "total_sedes": 0, "total_municipios": 0,
                "porcentaje_geocodificado": 0, "entradas_directorio": 0,
                "total_territorios": 0, "ultima_actualizacion": None,
                "cit_convenio": 0, "cit_protocolo": 0,
                "sedes_convenio": 0, "sedes_protocolo": 0,
                "municipios_convenio": 0, "municipios_protocolo": 0}


@app.get("/api/cits")
async def get_cits():
    try:
        data = db_manager.get_active_cit_data()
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
        for i, cit in enumerate(data):
            municipios_en_area = [m for m in cit.get("municipios", []) if m.get("en_area_influencia")]
            poblacion = sum(m.get("poblacion", 0) for m in municipios_en_area)
            result.append({
                "id": cit["id"],
                "nombre": cit["nombre_cit"],
                "sedes": len(cit.get("sedes", [])),
                "municipios": len(municipios_en_area),
                "poblacion": poblacion,
                "fecha_carga": cit.get("fecha_carga", ""),
                "tipo_acuerdo": cit.get("tipo_acuerdo", "convenio"),
                "gradient": gradients[i % len(gradients)],
                "municipios_detalle": municipios_en_area[:5],
            })
        return {"cits": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/directorio")
async def get_directorio():
    try:
        entradas = db_manager.get_directorio()
        return {"entradas": entradas}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/admin/cits")
async def admin_cits():
    try:
        names = db_manager.get_cit_names()
        return {"nombres": names}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/admin/download-cit/{nombre}")
async def download_cit_excel(nombre: str):
    """Reconstruye y devuelve un Excel con los datos guardados del CIT."""
    try:
        data = db_manager.get_active_cit_data()
        cit = next((d for d in data if d.get("nombre_cit") == nombre), None)
        if not cit:
            raise HTTPException(status_code=404, detail="CIT no encontrado")

        # Hoja de municipios
        muns_rows = []
        for m in cit.get("municipios", []) or []:
            coords = m.get("coordenadas") or [None, None]
            muns_rows.append({
                "Municipio": m.get("nombre", ""),
                "Provincia": m.get("provincia", ""),
                "Poblacion": m.get("poblacion", ""),
                "Tiempo viaje (min)": m.get("tiempo_viaje", ""),
                "En area de influencia": "Si" if m.get("en_area_influencia") else "No",
                "Sede mas cercana": m.get("sede_mas_cercana", ""),
                "Distancia (km)": m.get("distancia_km", ""),
                "Latitud": coords[0] if coords else None,
                "Longitud": coords[1] if coords else None,
                "Nombre CIT": cit.get("nombre_cit", ""),
            })
        df_muns = pd.DataFrame(muns_rows)

        # Hoja de sedes
        sedes_rows = []
        for s in cit.get("sedes", []) or []:
            coords = s.get("coordenadas") or [None, None]
            sedes_rows.append({
                "Sede": s.get("nombre", ""),
                "Tipo": s.get("tipo", ""),
                "Latitud": coords[0] if coords else None,
                "Longitud": coords[1] if coords else None,
                "Nombre CIT": cit.get("nombre_cit", ""),
            })
        df_sedes = pd.DataFrame(sedes_rows)

        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df_muns.to_excel(writer, sheet_name="Municipios", index=False)
            df_sedes.to_excel(writer, sheet_name="Sedes", index=False)
        buf.seek(0)

        safe = "".join(c if c.isalnum() or c in "-_ " else "_" for c in nombre).strip().replace(" ", "_")
        filename = f"CIT_{safe}.xlsx"
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/map", response_class=HTMLResponse)
async def serve_map(cit: Optional[str] = None):
    try:
        return HTMLResponse(content=_get_map_html(cit_filter=cit))
    except Exception as e:
        return HTMLResponse(content=f"<html><body>Error: {e}</body></html>")


@app.get("/api/cit-names")
async def get_cit_names():
    try:
        data = db_manager.get_active_cit_data()
        names = sorted({d.get("nombre_cit", "") for d in data if d.get("nombre_cit")})
        return {"names": names}
    except Exception as e:
        return {"names": []}


# ── Admin endpoints ────────────────────────────────────────────────────────────

@app.post("/api/admin/login")
async def admin_login(request: Request):
    body = await request.json()
    if body.get("code") == ADMIN_CODE:
        return {"success": True}
    raise HTTPException(status_code=401, detail="Codigo incorrecto")


@app.delete("/api/admin/cit/{nombre}")
async def admin_delete_cit(nombre: str):
    try:
        deleted = db_manager.delete_cit_by_name(nombre)
        _map_cache.clear()
        return {"success": True, "eliminados": deleted}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/admin/upload-directorio")
async def upload_directorio(file: UploadFile = File(...)):
    try:
        contents = await file.read()
        df = pd.read_excel(io.BytesIO(contents))
        col_map = {
            "Territorio": "territorio",
            "Nombre CIT": "nombre_cit",
            "Dirección postal": "direccion_postal",
            "Persona de contacto": "persona_contacto",
            "Correo de contacto": "correo_contacto",
            "Teléfono de la oficina ": "telefono",
            "Teléfono de la oficina": "telefono",
        }
        df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
        required = ["territorio", "nombre_cit", "persona_contacto", "correo_contacto"]
        missing = [c for c in required if c not in df.columns]
        if missing:
            raise HTTPException(status_code=400, detail=f"Faltan columnas: {missing}. Encontradas: {df.columns.tolist()}")
        entradas = []
        for _, row in df.iterrows():
            entradas.append({
                "territorio": str(row.get("territorio", "") or ""),
                "nombre_cit": str(row.get("nombre_cit", "") or ""),
                "direccion_postal": str(row.get("direccion_postal", "") or ""),
                "persona_contacto": str(row.get("persona_contacto", "") or ""),
                "correo_contacto": str(row.get("correo_contacto", "") or ""),
                "telefono": str(row.get("telefono", "") or ""),
            })
        total = db_manager.save_directorio(entradas)
        return {"success": True, "total": total}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/admin/upload-cit")
async def upload_cit(
    file: UploadFile = File(...),
    filtrar_radio: str = Form("true"),
    radio_km: str = Form("30"),
    tipo_acuerdo: str = Form("convenio"),
):
    try:
        contents = await file.read()

        # Wrapper que imita el objeto Streamlit UploadedFile
        class _FakeFile(io.BytesIO):
            def __init__(self, data: bytes, name: str):
                super().__init__(data)
                self.name = name

        fake = _FakeFile(contents, file.filename)
        excel_data = excel_processor.process_file(fake)

        if not excel_data:
            raise HTTPException(status_code=400, detail="No se pudo procesar el archivo Excel. Verifica que tenga la columna 'municipio' o similar.")

        # Geocodificar municipios
        municipios_procesados = []
        for municipio in excel_data["municipios"]:
            coords = geocoding_service.geocode_location(municipio["nombre"])
            if coords:
                municipio["coordenadas"] = coords
            municipios_procesados.append(municipio)

        # Geocodificar sedes
        sedes_procesadas = []
        for sede in excel_data["sede_info"]["sedes"]:
            coords = geocoding_service.geocode_location(sede["nombre"])
            if coords:
                sede["coordenadas"] = coords
            sedes_procesadas.append(sede)

        use_radio = filtrar_radio.lower() == "true"
        radio = float(radio_km) if use_radio else None

        municipios_con_area = influence_calculator.calcular_influencia(
            municipios_procesados, sedes_procesadas, radio_km=radio
        )

        db_manager.save_cit_data(
            nombre_cit=excel_data["sede_info"]["cit_principal"],
            archivo_original=file.filename,
            sedes_data=sedes_procesadas,
            municipios_data=municipios_con_area,
            radio_influencia=float(radio_km),
            tipo_acuerdo=tipo_acuerdo,
        )
        _map_cache.clear()

        return {
            "success": True,
            "nombre_cit": excel_data["sede_info"]["cit_principal"],
            "municipios_incluidos": len(municipios_con_area),
            "sedes": len(sedes_procesadas),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Serve logo & frontend ──────────────────────────────────────────────────────

@app.get("/_assets/logo.png")
async def serve_logo():
    if LOGO_PATH.exists():
        return FileResponse(str(LOGO_PATH), media_type="image/png")
    raise HTTPException(status_code=404, detail="Logo no encontrado")


@app.get("/{full_path:path}", response_class=HTMLResponse)
async def serve_frontend(full_path: str, request: Request):
    if FRONTEND_HTML.exists():
        return HTMLResponse(
            content=FRONTEND_HTML.read_text(encoding="utf-8"),
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "Expires": "0",
            },
        )
    return HTMLResponse(content="<h1>Frontend no encontrado</h1>", status_code=404)


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=5000, reload=False)
