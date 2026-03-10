import pandas as pd
import streamlit as st
from typing import Dict, List, Optional

class ExcelProcessor:
    """
    Procesador de archivos Excel para extraer información de municipios y sedes CIT
    """
    
    def __init__(self):
        self.column_mappings = {
            'municipio': ['municipio', 'municipios', 'nombre', 'nombre_municipio', 'municipality', 'ciudad', 'localidad', 'pueblo', 'poblacion_nombre', 'entidad', 'denominacion', 'denominación', 'nombre municipio', 'mun'],
            'poblacion': ['poblacion', 'población', 'habitantes', 'population', 'pop', 'nº habitantes', 'num habitantes', 'n habitantes', 'hab', 'censo', 'padron', 'padrón', 'poblacion total', 'nº hab'],
            'tiempo': ['tiempo', 'tiempo_viaje', 'minutos', 'travel_time', 'time', 'min', 'distancia tiempo', 'tiempo min'],
            'area_influencia': ['area_influencia', 'área_influencia', 'area de influencia', 'área de influencia', 'en_area', 'influence_area', 'dentro_area', 'incluido', 'area', 'área', 'influencia', 'zona'],
            'sede': ['sede', 'sedes', 'direccion_sede', 'dirección_sede', 'ubicacion_sede', 'cit_location', 'centro', 'oficina', 'sede cit', 'sede principal', 'delegacion', 'delegación', 'ubicacion', 'ubicación', 'capital'],
            'cit_principal': ['cit', 'cit_principal', 'provincia', 'region', 'centro_principal', 'territorio', 'comunidad'],
            'sede_secundaria': ['sede_secundaria', 'otras_sedes', 'sedes_adicionales', 'sucursal', 'sede secundaria', 'subsede'],
            'sede_asignada': ['sede_asignada', 'sede_municipio', 'sede_correspondiente', 'pertenece_a', 'asignado_a', 'sede específica', 'sede_especifica', 'asignacion', 'asignación']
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
                st.error("El archivo no contiene las columnas requeridas.")
                st.warning(f"Columnas encontradas en el Excel: **{', '.join(df.columns.tolist())}**")
                st.info("Se necesita al menos una columna de municipios. Nombres aceptados: municipio, municipios, nombre, localidad, ciudad, pueblo, denominacion, entidad, mun")
                return None
            
            # Extraer nombre del CIT del archivo (prioritario)
            filename = uploaded_file.name
            cit_name_from_file = self._extract_cit_name_from_filename(filename)
            
            # Extraer información de la sede
            sede_info = self._extract_sede_info(df, column_map, cit_name_from_file)
            
            # Extraer información de municipios
            municipios_info = self._extract_municipios_info(df, column_map)
            
            return {
                'sede_info': sede_info,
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
            'sede': None,
            'cit_principal': None,
            'sede_secundaria': None,
            'sede_asignada': None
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
    
    def _extract_cit_name_from_filename(self, filename: str) -> str:
        """
        Extrae el nombre del CIT del nombre del archivo
        
        Args:
            filename: Nombre del archivo Excel (ej: "CIT Cuenca.xlsx")
            
        Returns:
            Nombre del CIT extraído del archivo
        """
        # Remover extensión
        name_without_ext = filename.rsplit('.', 1)[0]
        
        # Si ya empieza con "CIT", usar tal como está
        if name_without_ext.upper().startswith('CIT'):
            return name_without_ext.strip()
        
        # Si no, agregar "CIT" al principio
        return f"CIT {name_without_ext.strip()}"
    
    def _extract_sede_info(self, df: pd.DataFrame, column_map: Dict[str, Optional[str]], cit_name_from_file: str = None) -> Dict:
        """
        Extrae información de la sede CIT
        
        Args:
            df: DataFrame con datos del Excel
            column_map: Mapeo de columnas identificadas
            cit_name_from_file: Nombre del CIT extraído del archivo (prioritario)
        """
        resultado = {
            'cit_principal': cit_name_from_file,  # Usar nombre del archivo como prioritario
            'sedes': []
        }
        
        # Solo si no tenemos nombre del archivo, intentar extraer de columnas
        if not resultado['cit_principal'] and column_map['cit_principal'] is not None:
            cit_values = df[column_map['cit_principal']].dropna().unique()
            if len(cit_values) > 0:
                resultado['cit_principal'] = str(cit_values[0]).strip()
        
        # Extraer sede principal
        if column_map['sede'] is not None:
            sede_values = df[column_map['sede']].dropna().unique()
            for sede in sede_values:
                if pd.notna(sede) and str(sede).strip():
                    resultado['sedes'].append({
                        'nombre': str(sede).strip(),
                        'tipo': 'principal'
                    })
        
        # Extraer sedes secundarias
        if column_map['sede_secundaria'] is not None:
            sede_sec_values = df[column_map['sede_secundaria']].dropna().unique()
            for sede in sede_sec_values:
                if pd.notna(sede) and str(sede).strip():
                    resultado['sedes'].append({
                        'nombre': str(sede).strip(),
                        'tipo': 'secundaria'
                    })
        
        # Fallback solo si no hay nombre de archivo ni de columnas
        if not resultado['cit_principal']:
            if resultado['sedes']:
                # Como último recurso, usar nombre de la primera sede pero con prefijo CIT
                primera_sede = resultado['sedes'][0]['nombre']
                if ',' in primera_sede:
                    provincia = primera_sede.split(',')[-1].strip()
                    resultado['cit_principal'] = f"CIT {provincia}"
                else:
                    resultado['cit_principal'] = f"CIT {primera_sede}"
            else:
                resultado['cit_principal'] = "CIT - Sin especificar"
        
        # Si no hay sedes, crear una por defecto usando el territorio del CIT
        if not resultado['sedes']:
            # Extraer territorio del nombre del CIT (quitar "CIT" del principio)
            territorio = resultado['cit_principal']
            if territorio.upper().startswith('CIT '):
                territorio = territorio[4:].strip()
            
            resultado['sedes'] = [{
                'nombre': f"{territorio}, España",
                'tipo': 'principal'
            }]
        
        return resultado
    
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
            
            # IMPORTANTE: La columna "area de influencia" contiene la sede específica asignada
            if column_map['area_influencia'] is not None and pd.notna(row[column_map['area_influencia']]):
                valor = str(row[column_map['area_influencia']]).strip()
                
                # Si contiene texto que parece nombre de sede, usarlo como sede específica
                if valor and valor.lower() not in ['sí', 'si', 'yes', 'true', '1', 'dentro', 'no', 'false', '0', 'fuera']:
                    municipio_data['sede_especifica'] = valor
                    municipio_data['declarado_en_area'] = True  # Si tiene sede asignada, está en área
                else:
                    # Si es un valor booleano, tratarlo como indicador tradicional
                    municipio_data['declarado_en_area'] = valor.lower() in ['sí', 'si', 'yes', 'true', '1', 'dentro']
                    municipio_data['sede_especifica'] = None
            else:
                municipio_data['declarado_en_area'] = False
                municipio_data['sede_especifica'] = None
            
            # Fallback: Buscar sede específica en columna dedicada si existe
            if not municipio_data.get('sede_especifica') and column_map['sede_asignada'] is not None and pd.notna(row[column_map['sede_asignada']]):
                municipio_data['sede_especifica'] = str(row[column_map['sede_asignada']]).strip()
            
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
