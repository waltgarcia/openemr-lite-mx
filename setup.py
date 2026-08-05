#!/usr/bin/env python3
"""
Setup de Integral Health — Instalacion configurable de modulos.

Uso:
    python setup.py                    # Menu interactivo
    python setup.py --list             # Listar modulos disponibles
    python setup.py --enable heridas   # Habilitar modulo desde CLI
    python setup.py --disable bariatria
    python setup.py --status           # Ver estado actual
"""

import os
import sys
import json
import argparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, 'modules_config.json')

MAGENTA = '\033[35m'
VERDE = '\033[32m'
AMARILLO = '\033[33m'
ROJO = '\033[31m'
RESET = '\033[0m'
NEGRITA = '\033[1m'


def cargar_config():
    with open(CONFIG_PATH) as f:
        return json.load(f)


def guardar_config(cfg):
    with open(CONFIG_PATH, 'w') as f:
        json.dump(cfg, f, indent=4)
    print(f"{VERDE}Configuracion guardada{RESET}")


def listar_modulos(cfg):
    print(f"\n{NEGRITA}Modulos disponibles:{RESET}\n")
    for nombre, mod in cfg['modules'].items():
        estado = f"{VERDE}✓ ACTIVO{RESET}" if mod['enabled'] else f"{AMARILLO}○ INACTIVO{RESET}"
        req = f" {ROJO}[OBLIGATORIO]{RESET}" if mod.get('required') else ""
        deps = f" (depende: {', '.join(mod['depends_on'])})" if mod.get('depends_on') else ""
        print(f"  {NEGRITA}{nombre}{RESET} {estado}{req}")
        print(f"    {mod['description']}{deps}")
        print()


def mostrar_estado(cfg):
    activos = [n for n, m in cfg['modules'].items() if m['enabled']]
    inactivos = [n for n, m in cfg['modules'].items() if not m['enabled']]
    print(f"\n{NEGRITA}Estado actual:{RESET}")
    print(f"  Modulos activos:   {VERDE}{', '.join(activos)}{RESET}")
    print(f"  Modulos inactivos: {AMARILLO}{', '.join(inactivos) if inactivos else '(ninguno)'}{RESET}")
    print()


def menu_interactivo(cfg):
    while True:
        os.system('clear' if os.name == 'posix' else 'cls')
        print(f"{MAGENTA}{NEGRITA}╔══════════════════════════════════════╗{RESET}")
        print(f"{MAGENTA}{NEGRITA}║   Integral Health — Instalador         ║{RESET}")
        print(f"{MAGENTA}{NEGRITA}╚══════════════════════════════════════╝{RESET}\n")

        opciones = []
        i = 1
        for nombre, mod in cfg['modules'].items():
            estado = f"{VERDE}[✓]{RESET}" if mod['enabled'] else f"{AMARILLO}[ ]{RESET}"
            req = f" {ROJO}(obligatorio){RESET}" if mod.get('required') else ""
            print(f"  {i}. {estado} {NEGRITA}{nombre}{RESET}{req}")
            print(f"     {mod['description']}")
            opciones.append(nombre)
            i += 1

        print(f"\n  {i}. {NEGRITA}Instalar con esta configuracion{RESET}")
        print(f"  {i+1}. Salir\n")

        try:
            sel = input(f"  {MAGENTA}Selecciona una opcion [1-{i+1}]: {RESET}").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n")
            return False

        if not sel:
            continue

        try:
            sel_num = int(sel)
        except ValueError:
            continue

        if 1 <= sel_num <= len(opciones):
            nombre = opciones[sel_num - 1]
            mod = cfg['modules'][nombre]
            if mod.get('required'):
                print(f"\n  {ROJO}Este modulo es obligatorio, no se puede deshabilitar.{RESET}")
                input("  Presiona Enter para continuar...")
                continue

            if mod['enabled']:
                # Deshabilitar
                mod['enabled'] = False
                # Deshabilitar modulos que dependan de este
                for otro_nombre, otro_mod in cfg['modules'].items():
                    if nombre in otro_mod.get('depends_on', []):
                        otro_mod['enabled'] = False
                guardar_config(cfg)
            else:
                # Habilitar (y dependencias)
                for dep in mod.get('depends_on', []):
                    cfg['modules'][dep]['enabled'] = True
                mod['enabled'] = True
                guardar_config(cfg)

        elif sel_num == len(opciones) + 1:
            return True  # Instalar
        elif sel_num == len(opciones) + 2:
            print(f"\n  {AMARILLO}Instalacion cancelada.{RESET}")
            return False


def main():
    parser = argparse.ArgumentParser(description='Integral Health — Instalador de modulos')
    parser.add_argument('--list', action='store_true', help='Listar modulos disponibles')
    parser.add_argument('--status', action='store_true', help='Ver estado actual')
    parser.add_argument('--enable', metavar='MODULO', help='Habilitar un modulo')
    parser.add_argument('--disable', metavar='MODULO', help='Deshabilitar un modulo')
    parser.add_argument('--interactive', action='store_true', help='Menu interactivo (default si no hay args)')

    args = parser.parse_args()

    if not os.path.exists(CONFIG_PATH):
        print(f"{ROJO}Error: {CONFIG_PATH} no encontrado.{RESET}")
        sys.exit(1)

    cfg = cargar_config()

    if args.list:
        listar_modulos(cfg)
        return

    if args.status:
        mostrar_estado(cfg)
        return

    if args.enable:
        if args.enable not in cfg['modules']:
            print(f"{ROJO}Error: modulo '{args.enable}' no existe.{RESET}")
            sys.exit(1)
        mod = cfg['modules'][args.enable]
        for dep in mod.get('depends_on', []):
            cfg['modules'][dep]['enabled'] = True
        mod['enabled'] = True
        guardar_config(cfg)
        print(f"{VERDE}Modulo '{args.enable}' habilitado.{RESET}")
        return

    if args.disable:
        if args.disable not in cfg['modules']:
            print(f"{ROJO}Error: modulo '{args.disable}' no existe.{RESET}")
            sys.exit(1)
        if cfg['modules'][args.disable].get('required'):
            print(f"{ROJO}Error: modulo '{args.disable}' es obligatorio.{RESET}")
            sys.exit(1)
        cfg['modules'][args.disable]['enabled'] = False
        guardar_config(cfg)
        print(f"{AMARILLO}Modulo '{args.disable}' deshabilitado.{RESET}")
        return

    # Default: interactive
    if menu_interactivo(cfg):
        print(f"\n{VERDE}{NEGRITA}Configuracion lista.{RESET}")
        activos = [n for n, m in cfg['modules'].items() if m['enabled']]
        print(f"Modulos a instalar: {', '.join(activos)}")
        print(f"\nEjecuta 'python run.py' para iniciar Integral Health con esta configuracion.\n")


if __name__ == '__main__':
    main()
