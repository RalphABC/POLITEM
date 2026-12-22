"""Linea de comandos: politem seed | importar | crear-usuario | activar | reindexar."""
from __future__ import annotations

import argparse
import secrets
import sys
from pathlib import Path

from sqlalchemy import select

from politem.application import actas, auditar, importar_esbye
from politem.application.activacion import generar_codigo
from politem.config import RAIZ, get_settings
from politem.infrastructure.db.models import Custodio
from politem.infrastructure.db.session import init_db, sesion
from politem.infrastructure.security import passwords

CLI = auditar.Actor(None, "cli", "admin", "local")
DEMO_PASS = "Demo-Politem-2026-Clave"


def _crear_usuario(s, ident: str, nombre: str, rol: str, clave: str | None) -> Custodio:
    u = s.scalar(select(Custodio).where(Custodio.identificacion == ident))
    if u is None:
        u = Custodio(identificacion=ident, nombre=nombre, rol=rol, unidad="Unidad de Bienes")
        s.add(u)
    u.rol = rol
    if clave:
        errs = passwords.validar_politica(clave)
        if errs:
            raise SystemExit("Contraseña inválida: " + " ".join(errs))
        u.password_hash = passwords.hashear(clave)
    s.flush()
    return u


def cmd_seed(args) -> None:
    cfg = get_settings()
    if cfg.es_prod:
        raise SystemExit("seed --demo no se permite con POLITEM_ENV=prod")
    init_db()
    archivo = Path(args.archivo) if args.archivo else RAIZ / "data" / "sample" / "esbye_ficticio.csv"
    with sesion("admin") as s:
        _crear_usuario(s, "analista", "Analista Unidad de Bienes (demo)", "analista", DEMO_PASS)
        _crear_usuario(s, "admin", "Administrador (demo)", "admin", DEMO_PASS)
        imp, res = importar_esbye.ejecutar(s, CLI, archivo.name, archivo.read_bytes())
        actas.asegurar_personal(s)  # firmantes de las actas (editables desde «Actas»)
        custs = list(s.scalars(select(Custodio).where(Custodio.rol == "custodio").order_by(Custodio.id).limit(3)))
        for c in custs:  # activa 3 custodios de demostracion
            c.password_hash = passwords.hashear(DEMO_PASS)
        ident = [c.identificacion for c in custs]
    print(f"Importados {imp.filas_ok} bienes ({imp.filas_rechazadas} rechazados).")
    print(f"Usuarios de demostración (clave: {DEMO_PASS}):")
    print("  admin / analista (el admin configura TOTP en su primer ingreso)")
    print("  custodios activados:", ", ".join(ident))


def cmd_importar(args) -> None:
    init_db()
    p = Path(args.archivo)
    with sesion("admin") as s:
        imp, res = importar_esbye.ejecutar(s, CLI, p.name, p.read_bytes())
    print(f"OK={imp.filas_ok} rechazadas={imp.filas_rechazadas} sin_mapear={imp.sin_mapear} faltantes={res.faltantes}")


def cmd_usuario(args) -> None:
    init_db()
    clave = args.clave or secrets.token_urlsafe(18)
    with sesion("admin") as s:
        _crear_usuario(s, args.identificacion, args.nombre, args.rol, clave)
    print(f"Usuario {args.identificacion} ({args.rol}) listo. Contraseña: {clave}")


def cmd_activar(args) -> None:
    with sesion("admin") as s:
        c = s.scalar(select(Custodio).where(Custodio.identificacion == args.identificacion))
        if not c:
            raise SystemExit("Custodio no encontrado")
        print("Código de activación (válido 72 h):", generar_codigo(s, CLI, c))


def cmd_reindexar(_args) -> None:
    with sesion("admin") as s:
        print("Reindexados:", importar_esbye.reindexar(s))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="politem")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("seed", help="Datos de demostración (solo desarrollo)")
    p.add_argument("--archivo")
    p.set_defaults(f=cmd_seed)
    p = sub.add_parser("importar")
    p.add_argument("archivo")
    p.set_defaults(f=cmd_importar)
    p = sub.add_parser("crear-usuario")
    p.add_argument("identificacion"); p.add_argument("nombre")
    p.add_argument("--rol", choices=["analista", "admin"], default="analista")
    p.add_argument("--clave")
    p.set_defaults(f=cmd_usuario)
    p = sub.add_parser("activar", help="Genera código de activación para un custodio")
    p.add_argument("identificacion")
    p.set_defaults(f=cmd_activar)
    sub.add_parser("reindexar").set_defaults(f=cmd_reindexar)
    args = ap.parse_args(argv)
    args.f(args)


if __name__ == "__main__":
    sys.exit(main())
