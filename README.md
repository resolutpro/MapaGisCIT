# CIT Mapper — Centros de Innovación Territorial

Aplicación GIS web para visualizar los Centros de Innovación Territorial (CIT) de España, sus sedes, áreas de influencia y directorio de contactos. Desarrollada para la Oficina Técnica NODO CIT (MITECO-CIUDEN).

---

## Índice

1. [Descripción general](#descripción-general)
2. [Arquitectura del sistema](#arquitectura-del-sistema)
3. [Estructura de archivos](#estructura-de-archivos)
4. [Base de datos](#base-de-datos)
5. [API REST](#api-rest)
6. [Módulos de procesamiento](#módulos-de-procesamiento)
7. [Frontend](#frontend)
8. [Pipeline de datos](#pipeline-de-datos)
9. [Dependencias](#dependencias)
10. [Ejecución local](#ejecución-local)

---

## Descripción general

CIT Mapper es una aplicación web full-stack que permite:

- **Cargar** archivos Excel con datos de municipios por CIT y geocodificarlos automáticamente contra la API de Nominatim (OpenStreetMap).
- **Visualizar** en un mapa interactivo (Folium) todas las sedes, municipios asignados y áreas de influencia de cada CIT.
- **Consultar** estadísticas comparativas entre centros (municipios, población, sedes).
- **Gestionar** un directorio de contactos por territorio.
- **Administrar** los datos cargados (alta y baja de CIT) desde un panel protegido por contraseña.

Los datos son **acumulativos y persistentes**: cada Excel subido se agrega al mapa global sin borrar los anteriores, y todo queda almacenado en PostgreSQL.

---

## Arquitectura del sistema

```
┌─────────────────────────────────────────────────────────┐
│                        Cliente                          │
│          Navegador web — Vanilla HTML/CSS/JS            │
│  (index.html servido como SPA desde FastAPI)            │
└──────────────────────┬──────────────────────────────────┘
                       │ HTTP / REST JSON
┌──────────────────────▼──────────────────────────────────┐
│                  Backend — FastAPI                       │
│              Python 3.11 · Puerto 5000                  │
│                                                         │
│  ┌─────────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │ExcelProcessor│ │GeocodingService│ │InfluenceCalc. │  │
│  └─────────────┘  └──────────────┘  └───────────────┘  │
│  ┌─────────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │ MapBuilder  │  │ CacheManager │  │DatabaseManager│  │
│  └─────────────┘  └──────────────┘  └───────────────┘  │
└──────────────────────┬──────────────────────────────────┘
                       │ SQLAlchemy ORM
┌──────────────────────▼──────────────────────────────────┐
│              PostgreSQL (Replit managed)                 │
│   Tablas: cit_data · directorio_cit                     │
└─────────────────────────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────┐
│          Nominatim API (OpenStreetMap)                   │
│          Geocodificación gratuita para España            │
└─────────────────────────────────────────────────────────┘
```

**Stack tecnológico:**

| Capa | Tecnología |
|---|---|
| Backend | FastAPI 0.104 + Uvicorn |
| Base de datos | PostgreSQL 16 vía SQLAlchemy 2.0 |
| Mapas | Folium 0.20 (genera HTML Leaflet.js) |
| Geocodificación | Nominatim / OpenStreetMap (sin API key) |
| Frontend | Vanilla HTML5 / CSS3 / JavaScript (SPA) |
| Procesamiento datos | Pandas, NumPy, SciPy |
| Runtime | Python 3.11 |

---

## Estructura de archivos

```
/
├── backend/
│   ├── main.py                 # Servidor FastAPI — rutas, lógica de caché de mapa
│   ├── requirements.txt        # Dependencias Python
│   └── __init__.py
│
├── modules/                    # Módulos de procesamiento (compartidos)
│   ├── excel_processor.py      # Parseo y normalización de Excel
│   ├── geocoding_service.py    # Geocodificación con Nominatim
│   ├── influence_calculator.py # Distancias Haversine y polígonos convexos
│   ├── map_builder.py          # Construcción del mapa Folium con capas
│   ├── cache_manager.py        # Caché de coordenadas en base de datos
│   └── database_manager.py     # ORM SQLAlchemy — CRUD sobre PostgreSQL
│
├── frontend/
│   └── public/
│       └── index.html          # SPA completa (HTML + CSS + JS inline)
│
├── exports/                    # Mapas Folium generados en disco (caché)
│   └── _map_*.html
│
├── attached_assets/            # Logo e imágenes estáticas
│   └── *.png
│
├── app.py                      # Versión Streamlit (backup, no usada en producción)
├── replit.md                   # Preferencias y notas del proyecto
└── README.md                   # Este archivo
```

> `frontend/src/` contiene código React residual de una versión anterior. No está compilado ni servido; es código muerto que puede ignorarse.

---

## Base de datos

La base de datos es PostgreSQL gestionada por Replit. La conexión se obtiene de la variable de entorno `DATABASE_URL`.

### Tabla `cit_data`

Almacena cada CIT cargado desde un Excel. Los datos complejos (sedes y municipios) se guardan como columnas JSON nativas de PostgreSQL.

| Columna | Tipo | Descripción |
|---|---|---|
| `id` | INTEGER (PK) | Identificador autoincremental |
| `nombre_cit` | VARCHAR(255) | Nombre del centro (extraído del nombre del archivo) |
| `archivo_original` | VARCHAR(255) | Nombre del archivo Excel cargado |
| `fecha_carga` | DATETIME | Timestamp UTC de la carga |
| `activo` | BOOLEAN | `true` = visible en mapa y estadísticas |
| `sedes_data` | JSON | Array de objetos sede: `{nombre, lat, lng, tipo}` |
| `municipios_data` | JSON | Array de objetos municipio: `{nombre, poblacion, lat, lng, en_area_influencia, distancia_km, sede_asignada}` |
| `radio_influencia` | FLOAT | Radio en km usado al procesar (por defecto 30) |
| `total_municipios` | INTEGER | Total de municipios en el Excel |
| `total_sedes` | INTEGER | Número de sedes del CIT |
| `municipios_geocodificados` | INTEGER | Municipios con coordenadas obtenidas |

### Tabla `directorio_cit`

Almacena los contactos de cada CIT. Múltiples personas por CIT se guardan como valores separados por `|` dentro de cada campo de texto.

| Columna | Tipo | Descripción |
|---|---|---|
| `id` | INTEGER (PK) | Identificador autoincremental |
| `territorio` | VARCHAR(255) | Territorio o comunidad autónoma |
| `nombre_cit` | VARCHAR(255) | Nombre del centro |
| `persona_contacto` | TEXT | Nombres separados por `|` |
| `correo_contacto` | TEXT | Emails separados por `|` |
| `telefono` | VARCHAR(255) | Teléfonos separados por `|` |
| `direccion_postal` | TEXT | Dirección de la sede |
| `fecha_actualizacion` | DATETIME | Timestamp de la última carga |

### Configuración de conexión

```python
# database_manager.py
engine = create_engine(
    os.environ["DATABASE_URL"],
    pool_pre_ping=True,   # Detecta conexiones rotas (SSL drops)
    pool_recycle=300      # Recicla conexiones cada 5 minutos
)
```

### Caché de mapas en memoria

El mapa Folium se genera bajo demanda y se almacena en el diccionario `_map_cache` (en memoria del proceso) con clave `{timestamp_ultima_actualizacion}|{filtro_cit}`. Se invalida automáticamente al subir o eliminar un CIT.

---

## API REST

Todos los endpoints están definidos en `backend/main.py`. El servidor escucha en el puerto `5000`.

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/` | Sirve el frontend SPA (`index.html`) |
| `GET` | `/map` | Devuelve el HTML del mapa Folium. Acepta `?cit=nombre` para filtrar |
| `GET` | `/api/health` | Health check `{"status": "ok"}` |
| `GET` | `/api/stats` | KPIs globales: CIT activos, sedes, municipios, última actualización |
| `GET` | `/api/cits` | Lista completa de CIT con estadísticas para la tabla de Estadísticas |
| `GET` | `/api/cit-names` | Nombres de todos los CIT activos (para el filtro del mapa) |
| `GET` | `/api/directorio` | Entradas del directorio de contactos |
| `GET` | `/api/admin/cits` | Lista de CIT para el selector de eliminación (Panel Admin) |
| `POST` | `/api/upload` | Sube y procesa un Excel de municipios. Campos: `file`, `admin_code`, `radio_km`, `usar_filtro` |
| `POST` | `/api/upload-directorio` | Sube un Excel de directorio. Campos: `file`, `admin_code` |
| `DELETE` | `/api/delete-cit` | Elimina un CIT. Body JSON: `{admin_code, nombre_cit}` |
| `GET` | `/_assets/{filename}` | Sirve archivos estáticos (logo) desde `attached_assets/` |

### Autenticación del Panel Admin

No hay JWT ni sesión de servidor. La autenticación es por contraseña simple: el cliente envía el campo `admin_code` en cada petición protegida y el backend lo compara con la constante `ADMIN_CODE = "CIT2025"`. La sesión se mantiene en `localStorage` del navegador.

---

## Módulos de procesamiento

### `excel_processor.py` — ExcelProcessor

Parsea el Excel y extrae la estructura de municipios y sedes.

- **Normalización de columnas:** convierte los nombres de columna a minúsculas y los mapea a campos internos mediante un diccionario de sinónimos (`column_mappings`). Soporta más de 60 variantes de nombre en español e inglés.
- **Detección de sedes:** busca columnas de tipo `sede`, `sede_secundaria` y `sede_asignada` para construir la lista de sedes del CIT. Si no hay columna de sede, usa el nombre del archivo.
- **Nombre del CIT:** se extrae del nombre del archivo Excel. Si no empieza por "CIT", se antepone automáticamente.
- **Columna obligatoria:** `municipio` (o cualquiera de sus sinónimos). Sin ella, el procesamiento falla con un error descriptivo.

### `geocoding_service.py` — GeocodingService

Obtiene las coordenadas geográficas de municipios y sedes consultando la API REST de Nominatim.

- **Endpoint:** `https://nominatim.openstreetmap.org/search`
- **Parámetros clave:** `countrycodes=ES`, `addressdetails=1`, `limit=3`
- **Delay entre peticiones:** 0,6 segundos para respetar los límites de uso de Nominatim.
- **Caché:** antes de hacer una petición HTTP, consulta `CacheManager`. Si las coordenadas ya existen en base de datos, las devuelve directamente sin llamar a la API.
- **Selección de resultado:** cuando Nominatim devuelve varios candidatos, el servicio aplica un ranking basado en el tipo de lugar (`city` > `town` > `village` > otros) para elegir el más apropiado.
- **Normalización:** elimina acentos y caracteres especiales del nombre antes de consultar para mejorar la tasa de acierto.

### `influence_calculator.py` — InfluenceCalculator

Calcula distancias y determina qué municipios pertenecen al área de influencia.

- **Distancia Haversine:** calcula la distancia geodésica en kilómetros entre dos pares de coordenadas (lat, lng), teniendo en cuenta la curvatura terrestre (radio terrestre = 6371 km).
- **Asignación a sede:** para cada municipio, calcula la distancia a todas las sedes del CIT y lo asigna a la más cercana.
- **Filtro de radio:** si `radio_km` es distinto de `None`, solo los municipios a menos de `radio_km` km de su sede más cercana se marcan como `en_area_influencia = True`.
- **Polígono convexo:** construye el casco convexo (convex hull con SciPy) del conjunto de municipios en área más la sede, expandido un 10% para garantizar cobertura total. Con menos de 3 puntos, dibuja un círculo.

### `map_builder.py` — MapBuilder

Genera el mapa Folium con todas las capas.

- **Mapa base:** OpenStreetMap, centrado en España (40.4168, -3.7038), zoom inicial 6.
- **`prefer_canvas=True`:** mejora el rendimiento con grandes cantidades de marcadores.
- **Capas (FeatureGroup):** `Sedes CIT`, `Áreas de Influencia`, `Municipios en Área`, `Municipios fuera de Área`. Todas controlables desde el `LayerControl` del mapa.
- **Colores de sedes:** la sede principal es siempre roja (`#e74c3c`). Las sedes secundarias reciben colores de una paleta rotativa de 20 colores para diferenciar CIT entre sí.
- **Marcadores:** las sedes usan iconos SVG de edificio (principal) o casa (secundaria) embebidos como `DivIcon`. Los municipios se dibujan como `CircleMarker`.
- **Popups:** cada elemento tiene un popup HTML con información detallada (nombre, población, distancia a sede, sede asignada). Sin emojis.
- **Exportación:** el mapa se guarda en `exports/_map_{filtro}.html` antes de devolverse al cliente.

### `cache_manager.py` — CacheManager

Persiste las coordenadas ya obtenidas para evitar repetir llamadas a Nominatim.

- Almacena pares `{nombre_normalizado: (lat, lng)}` en la base de datos PostgreSQL (o en un archivo JSON si la base de datos no está disponible).
- `get_coordinates(name)`: devuelve coordenadas si existen en caché.
- `save_coordinates(name, lat, lng)`: guarda nuevas coordenadas.

### `database_manager.py` — DatabaseManager

Capa de acceso a datos sobre SQLAlchemy.

- **`get_active_cit_data()`**: devuelve todos los registros `CITData` con `activo=True`, desserializando el JSON de sedes y municipios.
- **`save_cit_data(data)`**: inserta o actualiza un CIT en `cit_data`. Si ya existe un registro con el mismo `nombre_cit`, lo reemplaza.
- **`delete_cit(nombre_cit)`**: marca el registro como `activo=False` (soft delete) e invalida la caché del mapa.
- **`get_database_stats()`**: agrega estadísticas: CIT activos, total sedes, total municipios, porcentaje geocodificado.
- **`get_directorio()` / `save_directorio(df)`**: CRUD completo de la tabla `directorio_cit`. La carga es destructiva (borra y reinserta).
- **Pool de conexiones:** `pool_pre_ping=True` para detectar conexiones SSL caídas; `pool_recycle=300` para renovar conexiones cada 5 minutos.

---

## Frontend

El frontend es una Single Page Application escrita en Vanilla JavaScript sin frameworks ni bundler. Se sirve directamente desde FastAPI como un único archivo HTML.

**Archivo:** `frontend/public/index.html`

### Secciones (páginas)

La navegación es client-side: `setPage(name)` muestra/oculta divs con clase `.page` y actualiza el estado activo del tab.

| Página | ID DOM | Descripción |
|---|---|---|
| Inicio | `page-home` | Mapa iframe + KPIs + filtro por CIT |
| Estadísticas | `page-stats` | Tabla ordenable de CIT, rankings, paginación |
| Directorio | `page-dir` | Tarjetas de contacto por territorio, vista lista/cards |
| Admin | `page-admin` | Formulario de carga Excel, gestión y eliminación |

### Comunicación con el backend

Todas las llamadas al backend se hacen con `fetch()` a rutas relativas. El mapa se embebe como `<iframe src="/map?cit=...">` que se recarga al cambiar el filtro.

### Sesión de administrador

La contraseña introducida se guarda en `localStorage` con la clave `cit_admin_code`. Se envía en cada petición al Panel Admin. El botón de cerrar sesión borra esa clave.

### Diseño

- CSS custom properties (variables) para colores: `--navy`, `--blue2`, `--gray*`.
- Sin frameworks CSS externos. Sin emojis en ningún texto visible.
- Responsive básico con media query en 640px.
- Números con separador de miles mediante `toLocaleString('es-ES')`.

---

## Pipeline de datos

Flujo completo desde que el administrador sube un Excel hasta que aparece en el mapa:

```
Excel (.xlsx/.xls)
       │
       ▼
ExcelProcessor.process_file()
  · Normaliza nombres de columna
  · Detecta municipios, sedes, población
  · Extrae nombre del CIT del filename
       │
       ▼
GeocodingService.geocode_location()  [por cada municipio y sede]
  · Consulta caché local (DB)
  · Si no está: llama a Nominatim API (delay 0.6s)
  · Guarda resultado en caché
       │
       ▼
InfluenceCalculator
  · Calcula distancia Haversine municipio ↔ cada sede
  · Asigna municipio a sede más cercana
  · Aplica filtro de radio (si está activo)
  · Marca en_area_influencia = True/False
       │
       ▼
DatabaseManager.save_cit_data()
  · Inserta/reemplaza registro en cit_data
  · Invalida caché de mapas (_map_cache)
       │
       ▼
MapBuilder.create_map()   [bajo demanda al cargar /map]
  · Crea mapa Folium con capas por CIT
  · Dibuja sedes, municipios, polígonos
  · Exporta HTML a exports/
  · Almacena en _map_cache
       │
       ▼
Iframe en el frontend
```

---

## Dependencias

Definidas en `backend/requirements.txt`:

```
fastapi==0.104.1
uvicorn[standard]==0.24.0
python-multipart==0.0.6
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
streamlit==1.47.1        # usado como mock en el contexto FastAPI
requests==2.32.4
openpyxl==3.1.5
xlrd==2.0.2
pandas==2.3.1
folium==0.20.0
sqlalchemy==2.0.42
psycopg2-binary==2.9.10
scipy==1.16.1
```

> `streamlit` figura como dependencia porque los módulos de procesamiento importan `streamlit` para mostrar mensajes de progreso. En el contexto del servidor FastAPI se sustituye por un mock en `main.py` antes de importar los módulos, de modo que la dependencia real de Streamlit en producción es nula.

---

## Ejecución local

### Requisitos previos

- Python 3.11
- PostgreSQL accesible (Replit lo proporciona automáticamente; en local necesitas una instancia propia)
- Variable de entorno `DATABASE_URL` con la cadena de conexión PostgreSQL

### Arrancar el servidor

```bash
cd backend
python -m uvicorn main:app --host 0.0.0.0 --port 5000
```

La aplicación queda disponible en `http://localhost:5000`.

### En Replit

El workflow **"CIT Mapper App"** ejecuta automáticamente el comando anterior. Se puede arrancar, parar y reiniciar desde el panel de Replit sin necesidad de terminal.

---

## Notas de mantenimiento

- **Añadir un nuevo CIT:** subir su Excel desde el Panel Admin. No hay límite de número de CIT.
- **Actualizar un CIT existente:** subir un nuevo Excel con el mismo nombre de archivo. El sistema reemplaza los datos anteriores del mismo CIT.
- **Cambiar la contraseña de admin:** modificar la constante `ADMIN_CODE` en `backend/main.py` línea 52.
- **La caché de mapas** (`exports/`) puede borrarse manualmente sin consecuencias; se regenera automáticamente en la siguiente petición al mapa.
- **El archivo `app.py`** en la raíz es la versión Streamlit original del proyecto, conservada como backup. No está conectada a la base de datos actual y no debe usarse en producción.

---

*Oficina Técnica NODO CIT — MITECO-CIUDEN — 2026*
