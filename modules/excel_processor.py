import pandas as pd
import streamlit as st
from typing import Dict, List, Optional

class ExcelProcessor:
    """
    Procesador de archivos Excel para extraer información de municipios y sedes CIT
    """
    
    def __init__(self):
        # Posibles nombres de columnas que pueden aparecer en el Excel
        self.column_mappings = {
            'municipio': ['municipio', 'nombre', 'nombre_municipio', 'municipality', 'ciudad'],
            'poblacion': ['poblacion', 'población', 'habitantes', 'population', 'pop'],
            'tiempo': ['tiempo', 'tiempo_viaje', 'minutos', 'travel_time', 'time'],
            'area_influencia': ['area_influencia', 'área_influencia', 'en_area', 'influence_area', 'dentro_area'],
            'sede': ['sede', 'direccion_sede', 'dirección_sede', 'ubicacion_sede', 'cit_location']
        }
    
    def process_file(self, uploaded_file) -> Optional[Dict]:
        """
        Procesa un archivo Excel y extrae la información necesaria
        
        Args:
            uploaded_file: Archivo subido por Streamlit
            
        Returns:
            Dict con datos procesados o None si hay error
        """
        try:
            # Leer archivo Excel
            df = pd.read_excel(uploaded_file)
            
            # Normalizar nombres de columnas
            df.columns = df.columns.str.lower().str.strip()
            
            # Identificar columnas
            column_map = self._identify_columns(df.columns.tolist())
            
            if not self._validate_required_columns(column_map):
                st.error("❌ El archivo no contiene las columnas requeridas")
                return None
            
            # Extraer información de la sede
            sede_info = self._extract_sede_info(df, column_map)
            
            # Extraer información de municipios
            municipios_info = self._extract_municipios_info(df, column_map)
            
            return {
                'sede': sede_info,
                'municipios': municipios_info
            }
            
        except Exception as e:
            st.error(f"❌ Error leyendo archivo Excel: {str(e)}")
            return None
    
    def _identify_columns(self, columns: List[str]) -> Dict[str, Optional[str]]:
        """
        Identifica qué columnas del Excel corresponden a cada campo necesario
        """
        identified: Dict[str, Optional[str]] = {
            'municipio': None,
            'poblacion': None,
            'tiempo': None,
            'area_influencia': None,
            'sede': None
        }
        
        for field, possible_names in self.column_mappings.items():
            for col in columns:
                for possible_name in possible_names:
                    if possible_name in col.lower():
                        identified[field] = col
                        break
                if identified[field] is not None:
                    break
        
        return identified
    
    def _validate_required_columns(self, column_map: Dict[str, Optional[str]]) -> bool:
        """
        Valida que se hayan encontrado las columnas mínimas requeridas
        """
        required = ['municipio']  # Al menos necesitamos el nombre del municipio
        
        for field in required:
            if not column_map[field]:
                return False
        
        return True
    
    def _extract_sede_info(self, df: pd.DataFrame, column_map: Dict[str, Optional[str]]) -> str:
        """
        Extrae información de la sede CIT
        """
        if column_map['sede'] is not None:
            # Si hay columna específica de sede, tomar el primer valor no nulo
            sede_values = df[column_map['sede']].dropna().unique()
            if len(sede_values) > 0:
                return str(sede_values[0])
        
        # Si no hay información específica de sede, usar el nombre del archivo o pedir al usuario
        return "Sede CIT - Sin especificar"
    
    def _extract_municipios_info(self, df: pd.DataFrame, column_map: Dict[str, Optional[str]]) -> List[Dict]:
        """
        Extrae información de los municipios
        """
        municipios = []
        
        for _, row in df.iterrows():
            municipio_data = {}
            
            # Nombre del municipio (obligatorio)
            if column_map['municipio'] is not None and pd.notna(row[column_map['municipio']]):
                municipio_data['nombre'] = str(row[column_map['municipio']]).strip()
            else:
                continue  # Saltar filas sin nombre de municipio
            
            # Población (opcional)
            if column_map['poblacion'] is not None and pd.notna(row[column_map['poblacion']]):
                try:
                    municipio_data['poblacion'] = int(float(row[column_map['poblacion']]))
                except (ValueError, TypeError):
                    municipio_data['poblacion'] = 0
            else:
                municipio_data['poblacion'] = 0
            
            # Tiempo de viaje (opcional)
            if column_map['tiempo'] is not None and pd.notna(row[column_map['tiempo']]):
                try:
                    municipio_data['tiempo_viaje'] = float(row[column_map['tiempo']])
                except (ValueError, TypeError):
                    municipio_data['tiempo_viaje'] = 0
            else:
                municipio_data['tiempo_viaje'] = 0
            
            # Indicador de área de influencia (opcional)
            if column_map['area_influencia'] is not None and pd.notna(row[column_map['area_influencia']]):
                valor = str(row[column_map['area_influencia']]).lower()
                municipio_data['declarado_en_area'] = valor in ['sí', 'si', 'yes', 'true', '1', 'dentro']
            else:
                municipio_data['declarado_en_area'] = False
            
            municipios.append(municipio_data)
        
        return municipios
    
    def get_sample_template(self) -> pd.DataFrame:
        """
        Genera un DataFrame de ejemplo con la estructura esperada
        """
        sample_data = {
            'Municipio': ['Alcalá de Henares', 'Torrejón de Ardoz', 'San Fernando de Henares'],
            'Población': [195649, 132425, 41021],
            'Tiempo_Viaje': [15, 20, 25],
            'Área_Influencia': ['Sí', 'Sí', 'No'],
            'Sede': ['Madrid Tech Center', 'Madrid Tech Center', 'Madrid Tech Center']
        }
        
        return pd.DataFrame(sample_data)
