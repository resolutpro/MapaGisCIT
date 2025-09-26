
#!/usr/bin/env python3
"""
Script de migración para preservar datos existentes durante la migración a React + FastAPI
"""

import os
import shutil
import json
import sys
from datetime import datetime

def backup_current_data():
    """Hacer backup de datos actuales"""
    print("📦 Creando backup de datos actuales...")
    
    backup_dir = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    os.makedirs(backup_dir, exist_ok=True)
    
    # Backup de caché
    if os.path.exists("cache"):
        shutil.copytree("cache", f"{backup_dir}/cache")
        print("✅ Cache respaldado")
    
    # Backup de exports
    if os.path.exists("exports"):
        shutil.copytree("exports", f"{backup_dir}/exports")
        print("✅ Exports respaldados")
    
    # Backup de módulos (no necesario pero por seguridad)
    if os.path.exists("modules"):
        shutil.copytree("modules", f"{backup_dir}/modules")
        print("✅ Módulos respaldados")
    
    print(f"✅ Backup completado en: {backup_dir}")
    return backup_dir

def setup_backend():
    """Configurar estructura del backend"""
    print("🔧 Configurando backend FastAPI...")
    
    # Crear directorio backend si no existe
    os.makedirs("backend", exist_ok=True)
    
    # Crear __init__.py
    with open("backend/__init__.py", "w") as f:
        f.write("# Backend FastAPI para CIT Mapper\n")
    
    # Crear requirements.txt para backend
    backend_requirements = """
fastapi==0.104.1
uvicorn[standard]==0.24.0
python-multipart==0.0.6
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
streamlit==1.47.1
requests==2.32.4
openpyxl==3.1.5
xlrd==2.0.2
pandas==2.3.1
folium==0.20.0
sqlalchemy==2.0.42
psycopg2-binary==2.9.10
scipy==1.16.1
"""
    
    with open("backend/requirements.txt", "w") as f:
        f.write(backend_requirements.strip())
    
    print("✅ Backend configurado")

def setup_frontend():
    """Configurar estructura del frontend"""
    print("🎨 Configurando frontend React...")
    
    # Crear directorios necesarios
    dirs = [
        "frontend/src/components",
        "frontend/src/pages", 
        "frontend/src/services",
        "frontend/src/styles",
        "frontend/public"
    ]
    
    for dir_path in dirs:
        os.makedirs(dir_path, exist_ok=True)
    
    # Crear archivos básicos
    with open("frontend/src/index.js", "w") as f:
        f.write("""
import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';

const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
""".strip())
    
    # Crear favicon básico
    with open("frontend/public/favicon.ico", "w") as f:
        f.write("")  # Archivo vacío, se puede añadir favicon real después
    
    print("✅ Frontend configurado")

def update_workflow():
    """Actualizar workflow para incluir React + FastAPI"""
    print("⚙️ Actualizando configuración de workflows...")
    
    workflow_config = """
# Nuevo workflow para desarrollo
[[workflows.workflow]]
name = "Dev Full Stack"
author = "migration"

[[workflows.workflow.tasks]]
task = "shell.exec"
args = "cd backend && python main.py"
waitForPort = 8000

[[workflows.workflow.tasks]]
task = "shell.exec"
args = "cd frontend && npm start"
waitForPort = 3000

# Workflow para solo backend
[[workflows.workflow]]
name = "Backend API"
author = "migration"

[[workflows.workflow.tasks]]
task = "shell.exec"
args = "cd backend && python main.py"
waitForPort = 8000
"""
    
    # Crear archivo temporal con nueva configuración
    with open("new_workflows.txt", "w") as f:
        f.write(workflow_config)
    
    print("✅ Configuración de workflows preparada")
    print("📝 Revisa 'new_workflows.txt' para añadir a .replit")

def preserve_streamlit():
    """Mantener versión Streamlit como backup"""
    print("💾 Preservando versión Streamlit actual...")
    
    # Mover app.py actual a streamlit_backup
    if os.path.exists("app.py"):
        os.makedirs("streamlit_backup", exist_ok=True)
        shutil.copy2("app.py", "streamlit_backup/app.py")
        print("✅ app.py respaldado en streamlit_backup/")

def main():
    print("🚀 Iniciando migración a React + FastAPI")
    print("=" * 50)
    
    try:
        # 1. Backup de datos
        backup_dir = backup_current_data()
        
        # 2. Preservar Streamlit
        preserve_streamlit()
        
        # 3. Configurar backend
        setup_backend()
        
        # 4. Configurar frontend
        setup_frontend()
        
        # 5. Actualizar workflows
        update_workflow()
        
        print("\n" + "=" * 50)
        print("✅ MIGRACIÓN COMPLETADA EXITOSAMENTE")
        print("\n📋 PRÓXIMOS PASOS:")
        print("1. Instalar dependencias del frontend:")
        print("   cd frontend && npm install")
        print("\n2. Instalar dependencias del backend:")
        print("   cd backend && pip install -r requirements.txt")
        print("\n3. Configurar variable DATABASE_URL en Secrets")
        print("\n4. Iniciar desarrollo:")
        print("   - Backend: cd backend && python main.py")
        print("   - Frontend: cd frontend && npm start")
        print("\n5. Actualizar .replit con configuración en new_workflows.txt")
        print(f"\n💾 Backup de datos en: {backup_dir}")
        print("\n🔄 La aplicación Streamlit original se mantiene como respaldo")
        
    except Exception as e:
        print(f"\n❌ Error durante la migración: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
