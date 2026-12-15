"""Texto del consentimiento de datos personales (Ley 29733).

Es la fuente de verdad del texto que el frontend muestra en el paso "Confirmar"
(``frontend/src/features/inscripciones/consentimiento.ts``): el backend guarda la versión
aceptada y la huella SHA-256 de este texto exacto (``consentimientos.texto_sha256``).
Un test verifica que ambos textos coinciden.

⚠️ Texto provisional: lo debe revisar la academia antes de producción. Si cambia,
se publica una versión nueva y se conserva la anterior aquí, para poder verificar
los consentimientos ya aceptados.
"""

import hashlib

VERSION_VIGENTE = "2027-01"  # menores: acepta su madre, padre o tutor
VERSION_ADULTO = "2027-01-A"  # mayores de 18: acepta el propio alumno (titular)

TEXTOS: dict[str, str] = {
    "2027-01": (
        "Talentos AQP tratará los datos personales del alumno (nombres, apellidos, DNI,"
        " fecha de nacimiento y sexo) y los del apoderado (nombres, correo y celular) solo"
        " para gestionar la inscripción, la matrícula, los pagos, el carnet y la"
        " comunicación con la familia, conforme a la Ley N.° 29733, Ley de Protección de"
        " Datos Personales, y su reglamento.\n"
        "\n"
        "Los datos no se comparten con terceros, salvo con Mercado Pago para procesar el"
        " pago. Se conservan mientras el alumno esté inscrito y luego el tiempo que exija"
        " la ley.\n"
        "\n"
        "Como representante legal del menor, puede ejercer sus derechos de acceso,"
        " rectificación, cancelación y oposición escribiendo a la academia, y retirar este"
        " consentimiento en cualquier momento."
    ),
    "2027-01-A": (
        "Talentos AQP tratará mis datos personales (nombres, apellidos, DNI, fecha de"
        " nacimiento, sexo, correo y celular) solo para gestionar mi inscripción, la"
        " matrícula, los pagos, el carnet y la comunicación conmigo, conforme a la Ley"
        " N.° 29733, Ley de Protección de Datos Personales, y su reglamento.\n"
        "\n"
        "Los datos no se comparten con terceros, salvo con Mercado Pago para procesar el"
        " pago. Se conservan mientras esté inscrito y luego el tiempo que exija la ley.\n"
        "\n"
        "Como titular de los datos, puedo ejercer mis derechos de acceso, rectificación,"
        " cancelación y oposición escribiendo a la academia, y retirar este consentimiento"
        " en cualquier momento."
    ),
}


def huella(version: str) -> str | None:
    """SHA-256 del texto de esa versión, o None si la versión no existe."""
    texto = TEXTOS.get(version)
    return hashlib.sha256(texto.encode()).hexdigest() if texto is not None else None
