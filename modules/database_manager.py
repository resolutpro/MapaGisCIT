"""
Gestor de base de datos para CIT Mapper
Almacena datos de excels cargados y mantiene el historial de mapas
"""

import os
import json
import streamlit as st
from datetime import datetime
from typing import Dict, List, Optional, Any
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean, Float
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.dialects.postgresql import JSON

Base = declarative_base()

class CITData(Base):
    """Tabla para almacenar datos de CIT y sus municipios"""
    __tablename__ = 'cit_data'
    
    id = Column(Integer, primary_key=True)
    nombre_cit = Column(String(255), nullable=False)
    archivo_original = Column(String(255), nullable=False)
    fecha_carga = Column(DateTime, default=datetime.utcnow)
    activo = Column(Boolean, default=True)
    
    # Datos de sedes (JSON)
    sedes_data = Column(JSON)
    
    # Datos de municipios (JSON)
    municipios_data = Column(JSON)
    
    # Configuración del procesamiento
    radio_influencia = Column(Float, default=30.0)
    
    # Metadatos adicionales
    total_municipios = Column(Integer)
    total_sedes = Column(Integer)
    municipios_geocodificados = Column(Integer)
    
    def __repr__(self):
        return f"<CITData(nombre='{self.nombre_cit}', archivo='{self.archivo_original}')>"

# Función global cacheada para datos CIT (fuera de la clase para hash correcto)
@st.cache_data(ttl=3600, show_spinner=False)
def _get_cached_cit_data(db_url: str, cache_key: str) -> List[Dict]:
    """
    Obtiene datos CIT de la base de datos (CACHEADO GLOBALMENTE)
    
    Args:
        db_url: URL de conexión a la base de datos
        cache_key: Timestamp para invalidación de caché
    """
    engine = create_engine(db_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionLocal()
    
    try:
        records = session.query(CITData).filter(CITData.activo.is_(True)).all()
        
        result = []
        for record in records:
            result.append({
                'id': record.id,
                'nombre_cit': record.nombre_cit,
                'archivo_original': record.archivo_original,
                'fecha_carga': record.fecha_carga.strftime("%Y-%m-%d %H:%M:%S"),
                'sedes': record.sedes_data,
                'municipios': record.municipios_data,
                'radio_influencia': record.radio_influencia,
                'total_municipios': record.total_municipios,
                'total_sedes': record.total_sedes,
                'municipios_geocodificados': record.municipios_geocodificados,
                'coordenadas_sede': record.sedes_data[0]['coordenadas'] if record.sedes_data else None,
                'timestamp': record.fecha_carga.strftime("%Y-%m-%d %H:%M:%S")
            })
        
        return result
        
    finally:
        session.close()

class DatabaseManager:
    """Gestor de base de datos para la aplicación CIT Mapper"""
    
    def __init__(self):
        self.db_url = os.getenv('DATABASE_URL')
        if not self.db_url:
            raise ValueError("DATABASE_URL no está configurada")
        
        self.engine = create_engine(self.db_url)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        
        # Crear tablas si no existen
        Base.metadata.create_all(bind=self.engine)
    
    def save_cit_data(self, 
                      nombre_cit: str,
                      archivo_original: str,
                      sedes_data: List[Dict],
                      municipios_data: List[Dict],
                      radio_influencia: float = 30.0) -> int:
        """
        Guarda datos de un CIT en la base de datos
        """
        session = self.SessionLocal()
        try:
            # Desactivar registros anteriores del mismo CIT
            existing_records = session.query(CITData).filter(
                CITData.nombre_cit == nombre_cit
            ).all()
            
            for record in existing_records:
                record.activo = False
            
            # Crear nuevo registro
            municipios_geocodificados = len([m for m in municipios_data if 'coordenadas' in m])
            
            cit_record = CITData(
                nombre_cit=nombre_cit,
                archivo_original=archivo_original,
                sedes_data=sedes_data,
                municipios_data=municipios_data,
                radio_influencia=radio_influencia,
                total_municipios=len(municipios_data),
                total_sedes=len(sedes_data),
                municipios_geocodificados=municipios_geocodificados
            )
            
            session.add(cit_record)
            session.commit()
            session.refresh(cit_record)
            
            return cit_record.id
            
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    def get_last_update_timestamp(self) -> str:
        """
        Obtiene el timestamp de la última actualización para invalidación de caché
        """
        session = self.SessionLocal()
        try:
            latest = session.query(CITData).filter(CITData.activo.is_(True)).order_by(CITData.fecha_carga.desc()).first()
            if latest:
                return latest.fecha_carga.strftime("%Y-%m-%d %H:%M:%S")
            return "no_data"
        finally:
            session.close()
    
    def get_active_cit_data(self) -> List[Dict]:
        """
        Obtiene todos los CIT activos (usa caché global inteligente)
        """
        cache_key = self.get_last_update_timestamp()
        # Usar función global cacheada con parámetros hasheables
        return _get_cached_cit_data(self.db_url, cache_key)
    
    def get_cit_history(self, nombre_cit: Optional[str] = None) -> List[Dict]:
        """
        Obtiene el historial de cargas de CIT
        """
        session = self.SessionLocal()
        try:
            query = session.query(CITData)
            if nombre_cit:
                query = query.filter(CITData.nombre_cit == nombre_cit)
            
            records = query.order_by(CITData.fecha_carga.desc()).all()
            
            result = []
            for record in records:
                result.append({
                    'id': record.id,
                    'nombre_cit': record.nombre_cit,
                    'archivo_original': record.archivo_original,
                    'fecha_carga': record.fecha_carga.strftime("%Y-%m-%d %H:%M:%S"),
                    'activo': record.activo,
                    'total_municipios': record.total_municipios,
                    'total_sedes': record.total_sedes,
                    'municipios_geocodificados': record.municipios_geocodificados
                })
            
            return result
            
        finally:
            session.close()
    
    def delete_cit_by_name(self, nombre_cit: str) -> int:
        """
        Elimina todos los registros de un CIT por nombre
        """
        session = self.SessionLocal()
        try:
            records = session.query(CITData).filter(CITData.nombre_cit == nombre_cit).all()
            count = len(records)
            for record in records:
                session.delete(record)
            session.commit()
            return count
        except Exception as e:
            session.rollback()
            raise Exception(f"Error eliminando CIT {nombre_cit}: {str(e)}")
        finally:
            session.close()
    
    def get_cit_names(self) -> List[str]:
        """
        Obtiene lista de nombres únicos de CIT en la base de datos
        """
        session = self.SessionLocal()
        try:
            names = session.query(CITData.nombre_cit).distinct().all()
            return [name[0] for name in names]
        except Exception as e:
            raise Exception(f"Error obteniendo nombres CIT: {str(e)}")
        finally:
            session.close()
    
    def get_provincias_from_cit(self) -> List[str]:
        """
        Extrae todas las provincias únicas de los CIT (desde nombre_cit)
        """
        session = self.SessionLocal()
        try:
            records = session.query(CITData.nombre_cit).filter(CITData.activo.is_(True)).distinct().all()
            provincias = set()
            for name_tuple in records:
                name = name_tuple[0]
                # Extraer provincia (formato: "CIT Provincia" o "Provincia")
                parts = name.replace("CIT", "").strip().split()
                if parts:
                    provincias.add(parts[0])
            return sorted(list(provincias))
        except Exception as e:
            return []
        finally:
            session.close()
    
    def filter_cit_data(self, 
                       cit_names: Optional[List[str]] = None,
                       provincias: Optional[List[str]] = None,
                       estado: Optional[str] = None,
                       fecha_desde: Optional[datetime] = None,
                       fecha_hasta: Optional[datetime] = None) -> List[Dict]:
        """
        Filtra datos CIT según criterios múltiples
        
        Args:
            cit_names: Lista de nombres CIT a incluir
            provincias: Lista de provincias a incluir
            estado: 'activo', 'inactivo' o None para todos
            fecha_desde: Fecha mínima de carga
            fecha_hasta: Fecha máxima de carga
        """
        session = self.SessionLocal()
        try:
            query = session.query(CITData)
            
            # Filtro por estado
            if estado == 'activo':
                query = query.filter(CITData.activo.is_(True))
            elif estado == 'inactivo':
                query = query.filter(CITData.activo.is_(False))
            
            # Filtro por nombres CIT
            if cit_names:
                query = query.filter(CITData.nombre_cit.in_(cit_names))
            
            # Filtro por provincias (búsqueda en nombre)
            if provincias:
                provincia_filters = []
                for prov in provincias:
                    provincia_filters.append(CITData.nombre_cit.ilike(f'%{prov}%'))
                from sqlalchemy import or_
                query = query.filter(or_(*provincia_filters))
            
            # Filtro por fechas
            if fecha_desde:
                query = query.filter(CITData.fecha_carga >= fecha_desde)
            if fecha_hasta:
                query = query.filter(CITData.fecha_carga <= fecha_hasta)
            
            records = query.order_by(CITData.fecha_carga.desc()).all()
            
            result = []
            for record in records:
                result.append({
                    'id': record.id,
                    'nombre_cit': record.nombre_cit,
                    'archivo_original': record.archivo_original,
                    'fecha_carga': record.fecha_carga.strftime("%Y-%m-%d %H:%M:%S"),
                    'sedes': record.sedes_data,
                    'municipios': record.municipios_data,
                    'radio_influencia': record.radio_influencia,
                    'total_municipios': record.total_municipios,
                    'total_sedes': record.total_sedes,
                    'municipios_geocodificados': record.municipios_geocodificados,
                    'coordenadas_sede': record.sedes_data[0]['coordenadas'] if record.sedes_data else None,
                    'timestamp': record.fecha_carga.strftime("%Y-%m-%d %H:%M:%S"),
                    'activo': record.activo
                })
            
            return result
            
        finally:
            session.close()
    
    def delete_cit_data(self, cit_id: int) -> bool:
        """
        Elimina datos de un CIT específico
        """
        session = self.SessionLocal()
        try:
            record = session.query(CITData).filter(CITData.id == cit_id).first()
            if record:
                session.delete(record)
                session.commit()
                return True
            return False
            
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    def toggle_cit_active(self, cit_id: int) -> bool:
        """
        Activa/desactiva un CIT específico
        """
        session = self.SessionLocal()
        try:
            record = session.query(CITData).filter(CITData.id == cit_id).first()
            if record:
                current_state = record.activo
                record.activo = not current_state
                session.commit()
                return record.activo
            return False
            
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    def get_database_stats(self) -> Dict:
        """
        Obtiene estadísticas de la base de datos
        """
        session = self.SessionLocal()
        try:
            total_cit = session.query(CITData).count()
            active_cit = session.query(CITData).filter(CITData.activo.is_(True)).count()
            
            # Estadísticas de municipios y sedes
            active_records = session.query(CITData).filter(CITData.activo.is_(True)).all()
            total_municipios = sum(getattr(r, 'total_municipios') or 0 for r in active_records)
            total_sedes = sum(getattr(r, 'total_sedes') or 0 for r in active_records)
            total_geocodificados = sum(getattr(r, 'municipios_geocodificados') or 0 for r in active_records)
            
            porcentaje = 0.0
            if total_municipios > 0:
                porcentaje = (total_geocodificados / total_municipios) * 100
            
            return {
                'total_cit_registros': total_cit,
                'cit_activos': active_cit,
                'total_municipios_activos': total_municipios,
                'total_sedes_activas': total_sedes,
                'municipios_geocodificados': total_geocodificados,
                'porcentaje_geocodificado': round(porcentaje, 2)
            }
            
        finally:
            session.close()