
from fastapi import FastAPI, HTTPException, UploadFile, File, Depends, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
import pandas as pd
import json
import os
import sys
import uvicorn
from pathlib import Path
import shutil
from datetime import datetime
from typing import List, Dict, Any, Optional

# Añadir el directorio modules al path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from modules.excel_processor import ExcelProcessor
from modules.geocoding_service import GeocodingService
from modules.influence_calculator import InfluenceCalculator
from modules.map_builder import MapBuilder
from modules.cache_manager import CacheManager
from modules.database_manager import DatabaseManager

app = FastAPI(title="CIT Mapper API", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://0.0.0.0:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inicializar servicios
cache_manager = CacheManager()
db_manager = DatabaseManager()
excel_processor = ExcelProcessor()
geocoding_service = GeocodingService(cache_manager)
influence_calculator = InfluenceCalculator()
map_builder = MapBuilder()

# Variable global para códigos de admin
ADMIN_CODES = {"admin123", "cit2024", "manager"}
admin_sessions = set()

# Endpoints de estado
@app.get("/api/health")
async def health_check():
    return {"status": "ok", "message": "CIT Mapper API funcionando"}

@app.get("/api/stats")
async def get_stats():
    try:
        stats = db_manager.get_stats()
        return {
            "total_cits": stats.get("total_cits", 0),
            "total_municipios": stats.get("total_municipios", 0),
            "municipios_geocodificados": stats.get("municipios_geocodificados", 0),
            "porcentaje_geocodificado": stats.get("porcentaje_geocodificado", 0)
        }
    except Exception as e:
        return {
            "total_cits": 0,
            "total_municipios": 0,
            "municipios_geocodificados": 0,
            "porcentaje_geocodificado": 0
        }

@app.get("/api/cits")
async def get_all_cits():
    try:
        cits_data = db_manager.get_all_cits_data()
        return {"cits": cits_data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error obteniendo CITs: {str(e)}")

@app.get("/api/map-data")
async def get_map_data():
    try:
        cits_data = db_manager.get_all_cits_data()
        
        map_data = {
            "centers": [],
            "areas": [],
            "municipalities": []
        }
        
        for cit_name, cit_info in cits_data.items():
            sedes = cit_info.get('sedes', [])
            municipios = cit_info.get('municipios', [])
            
            # Añadir sedes como centros
            for sede in sedes:
                if sede.get('lat') and sede.get('lon'):
                    map_data["centers"].append({
                        "id": f"{cit_name}_{sede.get('nombre', 'sede')}",
                        "name": f"CIT {cit_name} - {sede.get('nombre', 'Sede')}",
                        "lat": sede['lat'],
                        "lon": sede['lon'],
                        "type": "cit_sede"
                    })
            
            # Añadir área de influencia si existe
            if cit_info.get('area_influencia'):
                area = cit_info['area_influencia']
                if area.get('centro_lat') and area.get('centro_lon') and area.get('radio_km'):
                    map_data["areas"].append({
                        "id": f"area_{cit_name}",
                        "cit_name": cit_name,
                        "center_lat": area['centro_lat'],
                        "center_lon": area['centro_lon'],
                        "radius_km": area['radio_km']
                    })
            
            # Añadir municipios
            for municipio in municipios:
                if municipio.get('lat') and municipio.get('lon'):
                    map_data["municipalities"].append({
                        "id": f"{cit_name}_{municipio.get('nombre')}",
                        "name": municipio['nombre'],
                        "lat": municipio['lat'],
                        "lon": municipio['lon'],
                        "population": municipio.get('poblacion', 0),
                        "distance_km": municipio.get('distancia_km', 0),
                        "in_influence_area": municipio.get('en_area_influencia', False),
                        "cit_name": cit_name
                    })
        
        return map_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error obteniendo datos del mapa: {str(e)}")

# Endpoints de administración
@app.post("/api/admin/login")
async def admin_login(code: str = Form(...)):
    if code in ADMIN_CODES:
        session_id = f"admin_{datetime.now().timestamp()}"
        admin_sessions.add(session_id)
        return {"success": True, "session_id": session_id}
    else:
        raise HTTPException(status_code=401, detail="Código incorrecto")

@app.post("/api/admin/upload")
async def upload_excel(
    file: UploadFile = File(...),
    cit_name: str = Form(...),
    radius_km: float = Form(50.0)
):
    try:
        # Validar archivo Excel
        if not file.filename.endswith(('.xlsx', '.xls')):
            raise HTTPException(status_code=400, detail="Solo se permiten archivos Excel (.xlsx, .xls)")
        
        # Guardar archivo temporalmente
        temp_path = f"temp_{file.filename}"
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        try:
            # Procesar Excel
            result = excel_processor.process_excel(temp_path)
            
            if not result["success"]:
                raise HTTPException(status_code=400, detail=result["error"])
            
            data = result["data"]
            
            # Geocodificar sedes
            sedes_geocodificadas = []
            for sede in data["sedes"]:
                coords = geocoding_service.geocode_location(
                    sede["direccion"], 
                    sede.get("municipio", ""), 
                    "ES"
                )
                if coords:
                    sede["lat"], sede["lon"] = coords
                sedes_geocodificadas.append(sede)
            
            # Geocodificar municipios
            municipios_geocodificados = []
            for municipio in data["municipios"]:
                coords = geocoding_service.geocode_location(
                    municipio["nombre"], 
                    "", 
                    "ES"
                )
                if coords:
                    municipio["lat"], municipio["lon"] = coords
                municipios_geocodificados.append(municipio)
            
            # Calcular área de influencia
            if sedes_geocodificadas and any(s.get('lat') for s in sedes_geocodificadas):
                sede_principal = next(s for s in sedes_geocodificadas if s.get('lat'))
                centro_lat, centro_lon = sede_principal['lat'], sede_principal['lon']
                
                # Calcular distancias y área
                area_info = influence_calculator.calculate_influence_area(
                    centro_lat, centro_lon, municipios_geocodificados, radius_km
                )
                
                # Guardar en base de datos
                cit_data = {
                    "sedes": sedes_geocodificadas,
                    "municipios": municipios_geocodificados,
                    "area_influencia": area_info,
                    "fecha_subida": datetime.now().isoformat()
                }
                
                db_manager.save_cit_data(cit_name, cit_data)
                
                return {
                    "success": True,
                    "message": f"CIT {cit_name} procesado correctamente",
                    "stats": {
                        "sedes": len(sedes_geocodificadas),
                        "municipios": len(municipios_geocodificados),
                        "municipios_en_area": len([m for m in municipios_geocodificados if m.get('en_area_influencia')])
                    }
                }
            else:
                raise HTTPException(status_code=400, detail="No se pudieron geocodificar las sedes")
                
        finally:
            # Limpiar archivo temporal
            if os.path.exists(temp_path):
                os.remove(temp_path)
                
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error procesando archivo: {str(e)}")

@app.get("/api/export/html")
async def export_html():
    try:
        cits_data = db_manager.get_all_cits_data()
        
        if not cits_data:
            raise HTTPException(status_code=404, detail="No hay datos para exportar")
        
        # Generar mapa HTML
        mapa_html = map_builder.generate_complete_map(cits_data)
        
        # Guardar archivo
        export_path = f"exports/mapa_cit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        os.makedirs("exports", exist_ok=True)
        
        with open(export_path, "w", encoding="utf-8") as f:
            f.write(mapa_html)
        
        return FileResponse(
            export_path,
            media_type="text/html",
            filename=f"mapa_cit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error exportando mapa: {str(e)}")

@app.delete("/api/admin/cit/{cit_name}")
async def delete_cit(cit_name: str):
    try:
        db_manager.delete_cit_data(cit_name)
        return {"success": True, "message": f"CIT {cit_name} eliminado correctamente"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error eliminando CIT: {str(e)}")

# Servir archivos estáticos del frontend
if os.path.exists("../frontend/build"):
    app.mount("/static", StaticFiles(directory="../frontend/build/static"), name="static")
    
    @app.get("/{full_path:path}")
    async def serve_react_app(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404)
        return FileResponse("../frontend/build/index.html")

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
