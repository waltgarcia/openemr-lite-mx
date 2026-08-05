#!/usr/bin/env python3
"""Integral Health - Entry Point"""
import os
import sys

# macOS: ensure Homebrew libraries are found by WeasyPrint
if sys.platform == 'darwin':
    brew_lib = '/opt/homebrew/lib'
    if os.path.isdir(brew_lib):
        env_key = 'DYLD_LIBRARY_PATH'
        existing = os.environ.get(env_key, '')
        if brew_lib not in existing:
            os.environ[env_key] = f'{brew_lib}:{existing}' if existing else brew_lib

from app import create_app

app = create_app('development')

if __name__ == '__main__':
    print("Integral Health v2.0")
    print("http://localhost:5051")
    app.run(host='0.0.0.0', port=5051, debug=True)
