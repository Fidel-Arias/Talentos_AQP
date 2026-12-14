"""Crea el primer usuario admin (no hay registro público de admins).

Uso (la contraseña se pide por consola y no queda en el historial)::

    python -m app.modules.auth.crear_admin --correo propietario@ejemplo.com \\
        --nombres "Nombre" --apellidos "Apellido"

    # Con Docker Compose:
    docker compose exec api python -m app.modules.auth.crear_admin

Si no se pasa --correo se usa ADMIN_CORREO del .env.
"""

import argparse
import getpass
import sys

from app.core.config import get_settings
from app.core.errors import CorreoYaRegistrado
from app.db.session import SessionLocal
from app.modules.auth import service

MINIMO_CONTRASENA = 8


def _pedir_contrasena() -> str:
    contrasena = getpass.getpass("Contraseña del admin: ")
    if len(contrasena) < MINIMO_CONTRASENA:
        sys.exit(f"La contraseña debe tener al menos {MINIMO_CONTRASENA} caracteres.")
    if getpass.getpass("Repite la contraseña: ") != contrasena:
        sys.exit("Las contraseñas no coinciden.")
    return contrasena


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Crea el primer usuario admin.")
    parser.add_argument("--correo", default=get_settings().admin_correo)
    parser.add_argument("--nombres", default="Administrador")
    parser.add_argument("--apellidos", default="Talentos AQP")
    args = parser.parse_args(argv)

    if not args.correo:
        sys.exit("Indica --correo o define ADMIN_CORREO en el .env.")

    contrasena = _pedir_contrasena()
    with SessionLocal() as db:
        try:
            usuario = service.crear_usuario_admin(
                db, args.correo, contrasena, args.nombres, args.apellidos
            )
        except CorreoYaRegistrado:
            sys.exit(f"Ya existe un usuario con el correo {args.correo}.")
        db.commit()
        print(f"Admin creado: {usuario.email} (id {usuario.id}).")


if __name__ == "__main__":
    main()
