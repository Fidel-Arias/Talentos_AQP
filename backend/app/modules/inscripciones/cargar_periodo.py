"""Crea el periodo de inscripciones si no existe (diseño de datos §8.2).

El periodo no va en una migración porque sus fechas son provisionales y cambiarán.
Es idempotente: si ya existe un periodo con ese nombre, no lo modifica.

Uso (valores por defecto: periodo 2027 con inicio el lunes 4-ene-2027, primer día de las
clases de verano (E-02.4), e inscripciones abiertas; se corrige desde el panel admin)::

    python -m app.modules.inscripciones.cargar_periodo
    python -m app.modules.inscripciones.cargar_periodo --nombre 2027 --inicio 2027-01-04 \\
        --fin 2027-12-20 --corte 2027-01-04 --cerrado

    # Con Docker Compose:
    docker compose exec api python -m app.modules.inscripciones.cargar_periodo
"""

import argparse
from datetime import date

from sqlalchemy import select

from app.db.session import SessionLocal
from app.modules.inscripciones.models import Periodo


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Crea el periodo de inscripciones.")
    parser.add_argument("--nombre", default="2027")
    parser.add_argument("--inicio", type=date.fromisoformat, default=date(2027, 1, 4))
    parser.add_argument("--fin", type=date.fromisoformat, default=date(2027, 12, 20))
    parser.add_argument(
        "--corte",
        type=date.fromisoformat,
        default=date(2027, 1, 4),
        help="Fecha a la que se calcula la edad para la categoría.",
    )
    parser.add_argument(
        "--minutos-reserva",
        type=int,
        default=2880,
        help="Duración de la reserva. 48 horas: el Yape cuenta cuando la academia lo registra.",
    )
    parser.add_argument("--cerrado", action="store_true", help="Crear con inscripciones cerradas.")
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        existente = db.scalar(select(Periodo).where(Periodo.nombre == args.nombre))
        if existente is not None:
            print(f"El periodo {args.nombre} ya existe (id {existente.id}); no se modifica.")
            return
        periodo = Periodo(
            nombre=args.nombre,
            fecha_inicio_clases=args.inicio,
            fecha_fin=args.fin,
            fecha_corte_edad=args.corte,
            minutos_reserva=args.minutos_reserva,
            inscripciones_abiertas=not args.cerrado,
        )
        db.add(periodo)
        db.commit()
        print(f"Periodo {periodo.nombre} creado (id {periodo.id}).")


if __name__ == "__main__":
    main()
