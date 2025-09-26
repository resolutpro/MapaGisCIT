
from fastapi import FastAPI, HTTPException, UploadFile, File, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
import os
import json
from datetime import datetime
from typing import List, Dict, Optional
import pandas as pd

# Importar módulos existentes
import sys
sys.path.append('../modules')

from modules.database_manager import DatabaseManager
from modules.excel_processor import ExcelProcessor
from modules.geocoding_service import GeocodingService
from modules.influence_calculator import InfluenceCalculator
from modules.map_builder import MapBuilder
from modules.cache_manager import CacheManager

app = FastAPI(
    title="CIT Mapper API",
    description="API para gestión de Centros de Innovación Territorial",
    version="2.0.0"
)

# CORS para permitir requests desde React
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://0.0.0.0:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Servicios globales
try:
    db_manager = DatabaseManager()
    cache_manager = CacheManager()
    geocoding_service = GeocodingService(cache_manager)
    excel_processor = ExcelProcessor()
    influence_calculator = InfluenceCalculator()
    map_builder = MapBuilder()
except Exception as e:
    print(f"Warning: Database not available, running in file mode: {e}")
    db_manager = None

# Variables de sesión simple (en producción usar Redis)
admin_sessions = {}
ADMIN_CODE = "CIT2025"

@app.get("/")
async def root():
    return {"message": "CIT Mapper API v2.0", "status": "active"}

@app.get("/api/stats")
async def get_stats():
    """Obtiene estadísticas del sistema"""
    try:
        if db_manager:
            stats = db_manager.get_database_stats()
        else:
            # Fallback sin base de datos
            stats = {
                'cit_activos': 0,
                'total_sedes_activas': 0,
                'total_municipios_activos': 0,
                'porcentaje_geocodificado': 0
            }
        
        # Añadir estadísticas de caché
        cache_stats = cache_manager.get_cache_stats()
        stats.update({
            'cache_locations': cache_stats.get('total_locations', 0),
            'cache_size_kb': cache_stats.get('file_size_kb', 0)
        })
        
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/cit-data")
async def get_cit_data():
    """Obtiene todos los datos de CIT activos"""
    try:
        if db_manager:
            data = db_manager.get_active_cit_data()
        else:
            data = []
        
        return {"data": data, "count": len(data)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/auth/admin")
async def admin_login(credentials: dict):
    """Autenticación de administrador"""
    code = credentials.get("code", "")
    
    if code == ADMIN_CODE:
        session_id = f"admin_{datetime.now().timestamp()}"
        admin_sessions[session_id] = {
            'created': datetime.now(),
            'expires': datetime.now().timestamp() + (24 * 3600)  # 24 horas
        }
        return {"success": True, "session_id": session_id}
    else:
        raise HTTPException(status_code=401, detail="Código incorrecto")

@app.post("/api/admin/upload-excel")
async def upload_excel(file: UploadFile = File(...), session_id: str = None):
    """Subir y procesar archivo Excel"""
    
    # Verificar sesión admin
    if not session_id or session_id not in admin_sessions:
        raise HTTPException(status_code=401, detail="Sesión no válida")
    
    if admin_sessions[session_id]['expires'] < datetime.now().timestamp():
        del admin_sessions[session_id]
        raise HTTPException(status_code=401, detail="Sesión expirada")
    
    try:
        # Procesar archivo Excel
        excel_data = excel_processor.process_file(file.file)
        if not excel_data:
            raise HTTPException(status_code=400, detail="Error procesando archivo Excel")
        
        # Geocodificar ubicaciones
        nome_cit = excel_data['sede_info']['cit_principal']
        sedes = excel_data['sede_info']['sedes']
        municipios = excel_data['municipios']
        
        # Geocodificar sedes
        for sede in sedes:
            coords = geocoding_service.geocode_location(sede['nombre'])
            if coords:
                sede['coordenadas'] = coords
        
        # Geocodificar municipios
        for municipio in municipios:
            coords = geocoding_service.geocode_location(municipio['nombre'])
            if coords:
                municipio['coordenadas'] = coords
                
                # Asignar a sede más cercana
                if sedes:
                    min_distance = float('inf')
                    closest_sede = None
                    
                    for sede in sedes:
                        if 'coordenadas' in sede:
                            distance = influence_calculator.calculate_distance(
                                coords, sede['coordenadas']
                            )
                            if distance < min_distance:
                                min_distance = distance
                                closest_sede = sede['nombre']
                    
                    municipio['sede_mas_cercana'] = closest_sede
                    municipio['distancia_km'] = round(min_distance, 2)
                    municipio['en_area_influencia'] = True  # Todos en área por defecto
        
        # Guardar en base de datos si está disponible
        if db_manager:
            cit_id = db_manager.save_cit_data(
                nombre_cit=nome_cit,
                archivo_original=file.filename,
                sedes_data=sedes,
                municipios_data=municipios,
                radio_influencia=30.0
            )
            
            return {
                "success": True,
                "message": f"CIT {nome_cit} procesado correctamente",
                "cit_id": cit_id,
                "municipios_geocodificados": len([m for m in municipios if 'coordenadas' in m])
            }
        else:
            return {
                "success": True,
                "message": "Archivo procesado (sin base de datos)",
                "municipios_geocodificados": len([m for m in municipios if 'coordenadas' in m])
            }
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error procesando archivo: {str(e)}")

@app.get("/api/admin/cit-list")
async def get_cit_list(session_id: str = None):
    """Obtiene lista de CIT para administración"""
    
    # Verificar sesión admin
    if not session_id or session_id not in admin_sessions:
        raise HTTPException(status_code=401, detail="Sesión no válida")
    
    try:
        if db_manager:
            cit_names = db_manager.get_cit_names()
            history = db_manager.get_cit_history()
        else:
            cit_names = []
            history = []
            
        return {"cit_names": cit_names, "history": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/admin/cit/{cit_name}")
async def delete_cit(cit_name: str, session_id: str = None):
    """Elimina un CIT"""
    
    # Verificar sesión admin
    if not session_id or session_id not in admin_sessions:
        raise HTTPException(status_code=401, detail="Sesión no válida")
    
    try:
        if db_manager:
            deleted_count = db_manager.delete_cit_by_name(cit_name)
            return {"success": True, "deleted_records": deleted_count}
        else:
            return {"success": False, "message": "Base de datos no disponible"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/export/html")
async def export_html(filename: str = None):
    """Genera y devuelve archivo HTML del mapa"""
    try:
        if not filename:
            filename = f"mapa_cit_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Obtener datos
        if db_manager:
            cit_data = db_manager.get_active_cit_data()
        else:
            cit_data = []
        
        if not cit_data:
            raise HTTPException(status_code=404, detail="No hay datos para exportar")
        
        # Crear mapa
        mapa = map_builder.create_map(cit_data)
        
        # Crear directorio exports si no existe
        os.makedirs("exports", exist_ok=True)
        
        export_path = f"exports/{filename}.html"
        mapa.save(export_path)
        
        return FileResponse(
            export_path,
            media_type="text/html",
            filename=f"{filename}.html"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
