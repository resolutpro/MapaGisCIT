"""
Gestor de base de datos para CIT Mapper
Almacena datos de excels cargados y mantiene el historial de mapas
"""

import os
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean, Float, inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.dialects.postgresql import JSON

Base = declarative_base()
LOGGER = logging.getLogger("cit_mapper.database")


def _utcnow_naive() -> datetime:
    """UTC sin zona para mantener compatibilidad con las columnas existentes."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _engine_kwargs(db_url: str) -> Dict[str, Any]:
    """Opciones comunes; exige TLS en PostgreSQL de producción por defecto."""
    environment = os.getenv("APP_ENV", "production").strip().lower()
    tls_default = environment not in {"development", "test"}
    tls_enabled = os.getenv("DB_SSL_REQUIRE", str(tls_default)).strip().lower() in {
        "1", "true", "yes", "on"
    }
    kwargs: Dict[str, Any] = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }
    if tls_enabled and db_url.lower().startswith(("postgresql://", "postgresql+psycopg2://")):
        kwargs["connect_args"] = {"sslmode": "require"}
    return kwargs

class DirectorioEntry(Base):
    """Tabla para almacenar el directorio de contactos CIT"""
    __tablename__ = 'directorio_cit'

    id = Column(Integer, primary_key=True)
    territorio = Column(String(255))
    nombre_cit = Column(String(255))
    direccion_postal = Column(Text)
    persona_contacto = Column(Text)
    correo_contacto = Column(Text)
    telefono = Column(String(255))
    fecha_actualizacion = Column(DateTime, default=_utcnow_naive)

    def __repr__(self):
        return f"<DirectorioEntry(nombre_cit='{self.nombre_cit}', territorio='{self.territorio}')>"

class CITData(Base):
    """Tabla para almacenar datos de CIT y sus municipios"""
    __tablename__ = 'cit_data'
    
    id = Column(Integer, primary_key=True)
    nombre_cit = Column(String(255), nullable=False)
    archivo_original = Column(String(255), nullable=False)
    fecha_carga = Column(DateTime, default=_utcnow_naive)
    activo = Column(Boolean, default=True)
    
    # Datos de sedes (JSON)
    sedes_data = Column(JSON)
    
    # Datos de municipios (JSON)
    municipios_data = Column(JSON)
    
    # Configuración del procesamiento
    radio_influencia = Column(Float, default=30.0)
    
    # Tipo de acuerdo: 'convenio' (por defecto) o 'protocolo'
    tipo_acuerdo = Column(String(20), default='convenio')
    
    # Metadatos adicionales
    total_municipios = Column(Integer)
    total_sedes = Column(Integer)
    municipios_geocodificados = Column(Integer)
    
    def __repr__(self):
        return f"<CITData(nombre='{self.nombre_cit}', archivo='{self.archivo_original}')>"


class GeocodeCache(Base):
    """Coordenadas persistentes para evitar consultas repetidas al geocodificador."""

    __tablename__ = "geocode_cache"

    location_key = Column(String(500), primary_key=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    updated_at = Column(DateTime, default=_utcnow_naive, onupdate=_utcnow_naive)

def _get_cached_cit_data(db_url: str, cache_key: str) -> List[Dict]:
    """
    Obtiene los datos CIT activos de la base de datos.
    
    Args:
        db_url: URL de conexión a la base de datos
        cache_key: Timestamp para invalidación de caché
    """
    engine = create_engine(db_url, **_engine_kwargs(db_url))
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
                'tipo_acuerdo': record.tipo_acuerdo or 'convenio',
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
        
        engine_kwargs = _engine_kwargs(self.db_url)
        engine_kwargs.update({"pool_size": 5, "max_overflow": 10})
        self.engine = create_engine(self.db_url, **engine_kwargs)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        
        # Crear tablas si no existen
        Base.metadata.create_all(bind=self.engine)
        
        # Migración: añadir columna tipo_acuerdo si no existe (para BDs antiguas)
        self._migrate_add_tipo_acuerdo()
    
    def _migrate_add_tipo_acuerdo(self):
        """Añade la columna tipo_acuerdo a cit_data si no existe (idempotente)."""
        try:
            columns = {column["name"] for column in inspect(self.engine).get_columns("cit_data")}
            with self.engine.begin() as conn:
                if "tipo_acuerdo" not in columns:
                    conn.execute(text(
                        "ALTER TABLE cit_data "
                        "ADD COLUMN tipo_acuerdo VARCHAR(20) DEFAULT 'convenio'"
                    ))
                conn.execute(text(
                    "UPDATE cit_data SET tipo_acuerdo = 'convenio' "
                    "WHERE tipo_acuerdo IS NULL"
                ))
        except SQLAlchemyError as exc:
            LOGGER.exception("No se pudo aplicar la migración de tipo_acuerdo")
            raise RuntimeError("No se pudo verificar el esquema de la base de datos") from exc

    def get_coordinates(self, location_name: str) -> Optional[tuple[float, float]]:
        """Obtiene coordenadas de la caché PostgreSQL/SQLAlchemy."""
        key = str(location_name).strip().casefold()[:500]
        if not key:
            return None
        session = self.SessionLocal()
        try:
            record = session.get(GeocodeCache, key)
            if not record:
                return None
            latitude, longitude = float(record.latitude), float(record.longitude)
            if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                return None
            return latitude, longitude
        finally:
            session.close()

    def save_coordinates(self, location_name: str, coordinates: tuple[float, float]) -> bool:
        """Guarda coordenadas mediante una operación idempotente."""
        key = str(location_name).strip().casefold()[:500]
        try:
            latitude, longitude = float(coordinates[0]), float(coordinates[1])
        except (TypeError, ValueError, IndexError):
            return False
        if not key or not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            return False
        session = self.SessionLocal()
        try:
            session.merge(
                GeocodeCache(
                    location_key=key,
                    latitude=latitude,
                    longitude=longitude,
                    updated_at=_utcnow_naive(),
                )
            )
            session.commit()
            return True
        except SQLAlchemyError:
            session.rollback()
            LOGGER.exception("No se pudo guardar la caché de geocodificación")
            return False
        finally:
            session.close()
    
    def save_cit_data(self, 
                      nombre_cit: str,
                      archivo_original: str,
                      sedes_data: List[Dict],
                      municipios_data: List[Dict],
                      radio_influencia: float = 30.0,
                      tipo_acuerdo: str = 'convenio') -> int:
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
            tipo_norm = (tipo_acuerdo or 'convenio').strip().lower()
            if tipo_norm not in ('convenio', 'protocolo'):
                tipo_norm = 'convenio'
            
            cit_record = CITData(
                nombre_cit=nombre_cit,
                archivo_original=archivo_original,
                sedes_data=sedes_data,
                municipios_data=municipios_data,
                radio_influencia=radio_influencia,
                tipo_acuerdo=tipo_norm,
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
    
    def save_directorio(self, entradas: List[Dict]) -> int:
        """
        Guarda el directorio completo de contactos CIT.
        Elimina el directorio anterior antes de insertar el nuevo.
        """
        session = self.SessionLocal()
        try:
            session.query(DirectorioEntry).delete()
            for entrada in entradas:
                entry = DirectorioEntry(
                    territorio=entrada.get('territorio', ''),
                    nombre_cit=entrada.get('nombre_cit', ''),
                    direccion_postal=entrada.get('direccion_postal', ''),
                    persona_contacto=entrada.get('persona_contacto', ''),
                    correo_contacto=entrada.get('correo_contacto', ''),
                    telefono=str(entrada.get('telefono', '') or ''),
                    fecha_actualizacion=_utcnow_naive()
                )
                session.add(entry)
            session.commit()
            return len(entradas)
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    def get_directorio(self) -> List[Dict]:
        """
        Obtiene todas las entradas del directorio de contactos
        """
        session = self.SessionLocal()
        try:
            records = session.query(DirectorioEntry).order_by(
                DirectorioEntry.territorio, DirectorioEntry.nombre_cit
            ).all()
            return [
                {
                    'id': r.id,
                    'territorio': r.territorio or '',
                    'nombre_cit': r.nombre_cit or '',
                    'direccion_postal': r.direccion_postal or '',
                    'persona_contacto': r.persona_contacto or '',
                    'correo_contacto': r.correo_contacto or '',
                    'telefono': r.telefono or '',
                    'fecha_actualizacion': r.fecha_actualizacion.strftime("%Y-%m-%d %H:%M:%S") if r.fecha_actualizacion else '',
                }
                for r in records
            ]
        finally:
            session.close()

    def count_directorio(self) -> int:
        """Cuenta las entradas del directorio"""
        session = self.SessionLocal()
        try:
            return session.query(DirectorioEntry).count()
        finally:
            session.close()

    def count_territorios(self) -> int:
        """Cuenta los territorios distintos en el directorio"""
        session = self.SessionLocal()
        try:
            return session.query(DirectorioEntry.territorio).filter(
                DirectorioEntry.territorio != None,
                DirectorioEntry.territorio != ''
            ).distinct().count()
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
            
            # Desglose por tipo de acuerdo
            cit_convenio = sum(1 for r in active_records if (getattr(r, 'tipo_acuerdo', None) or 'convenio') == 'convenio')
            cit_protocolo = sum(1 for r in active_records if (getattr(r, 'tipo_acuerdo', None) or 'convenio') == 'protocolo')
            sedes_convenio = sum((getattr(r, 'total_sedes') or 0) for r in active_records if (getattr(r, 'tipo_acuerdo', None) or 'convenio') == 'convenio')
            sedes_protocolo = sum((getattr(r, 'total_sedes') or 0) for r in active_records if (getattr(r, 'tipo_acuerdo', None) or 'convenio') == 'protocolo')
            municipios_convenio = sum((getattr(r, 'total_municipios') or 0) for r in active_records if (getattr(r, 'tipo_acuerdo', None) or 'convenio') == 'convenio')
            municipios_protocolo = sum((getattr(r, 'total_municipios') or 0) for r in active_records if (getattr(r, 'tipo_acuerdo', None) or 'convenio') == 'protocolo')
            
            return {
                'total_cit_registros': total_cit,
                'cit_activos': active_cit,
                'total_municipios_activos': total_municipios,
                'total_sedes_activas': total_sedes,
                'municipios_geocodificados': total_geocodificados,
                'porcentaje_geocodificado': round(porcentaje, 2),
                'cit_convenio': cit_convenio,
                'cit_protocolo': cit_protocolo,
                'sedes_convenio': sedes_convenio,
                'sedes_protocolo': sedes_protocolo,
                'municipios_convenio': municipios_convenio,
                'municipios_protocolo': municipios_protocolo,
            }
            
        finally:
            session.close()
