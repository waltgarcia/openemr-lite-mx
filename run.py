#!/usr/bin/env python3
"""OpenEMR Lite - Entry Point"""
from app import create_app

app = create_app('development')

if __name__ == '__main__':
    print("OpenEMR Lite v2.0")
    print("http://localhost:5051")
    print("Usuarios: admin/admin123 - doctor/doctor123")
    app.run(host='0.0.0.0', port=5051, debug=True)
