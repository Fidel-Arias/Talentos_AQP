"""Módulos de negocio (monolito modular).

Cada módulo vive en su carpeta con la misma estructura:

    modules/<modulo>/
        router.py      # Endpoints: validan y delegan. No tocan la BD.
        schemas.py     # Modelos Pydantic de entrada y salida.
        service.py     # Reglas de negocio. Lanza errores de app.core.errors.
        repository.py  # Consultas SQLAlchemy.
        models.py      # Tablas (registrarlas en app/db/models.py).

Un módulo no importa el repository ni los models de otro: solo su service.
"""
