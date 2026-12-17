"""Errores de dominio y formato único de respuesta de error (diseño 7.12).

Los services lanzan subclases de ``ErrorDominio``; los routers no capturan nada.
Un manejador global las traduce a ``{"codigo": ..., "mensaje": ...}``.
"""

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ErrorDominio(Exception):
    codigo: str = "ERROR"
    mensaje: str = "Ocurrió un error."
    http_status: int = status.HTTP_400_BAD_REQUEST

    def __init__(self, mensaje: str | None = None) -> None:
        if mensaje is not None:
            self.mensaje = mensaje
        super().__init__(self.mensaje)


class NoEncontrado(ErrorDominio):
    codigo = "NO_ENCONTRADO"
    mensaje = "El recurso no existe."
    http_status = status.HTTP_404_NOT_FOUND


class CupoAgotado(ErrorDominio):
    codigo = "CUPO_AGOTADO"
    mensaje = "La franja ya no tiene cupos disponibles."
    http_status = status.HTTP_409_CONFLICT


class MatriculaDuplicada(ErrorDominio):
    codigo = "MATRICULA_DUPLICADA"
    mensaje = "El alumno ya tiene una matrícula vigente en este periodo."
    http_status = status.HTTP_409_CONFLICT


class AlumnoYaRegistrado(ErrorDominio):
    """El DNI es de un alumno de otro apoderado. El mensaje no lo revela (privacidad)."""

    codigo = "ALUMNO_YA_REGISTRADO"
    mensaje = "No pudimos registrar este DNI. Comunícate con la academia."
    http_status = status.HTTP_409_CONFLICT


class InscripcionesCerradas(ErrorDominio):
    codigo = "INSCRIPCIONES_CERRADAS"
    mensaje = "Las inscripciones aún no están abiertas."
    http_status = status.HTTP_409_CONFLICT


class PlanSinPrecio(ErrorDominio):
    codigo = "PLAN_SIN_PRECIO"
    mensaje = "El plan elegido aún no tiene precio."
    http_status = status.HTTP_422_UNPROCESSABLE_CONTENT


class UniformeSinPrecio(ErrorDominio):
    codigo = "UNIFORME_SIN_PRECIO"
    mensaje = "El uniforme aún no tiene precio. Comunícate con la academia."
    http_status = status.HTTP_422_UNPROCESSABLE_CONTENT


class ConsentimientoDesactualizado(ErrorDominio):
    codigo = "CONSENTIMIENTO_DESACTUALIZADO"
    mensaje = "El texto del consentimiento cambió. Recarga la página y vuelve a aceptarlo."
    http_status = status.HTTP_422_UNPROCESSABLE_CONTENT


class OperacionDuplicada(ErrorDominio):
    codigo = "OPERACION_DUPLICADA"
    mensaje = "Ese número de operación ya se registró en otro pago."
    http_status = status.HTTP_409_CONFLICT


class MontoNoCoincide(ErrorDominio):
    codigo = "MONTO_NO_COINCIDE"
    mensaje = "El monto recibido no coincide con el total de la inscripción."
    http_status = status.HTTP_422_UNPROCESSABLE_CONTENT


class EstadoNoPermite(ErrorDominio):
    """La acción no aplica al estado actual de la inscripción."""

    codigo = "ESTADO_NO_PERMITE"
    mensaje = "La inscripción está en un estado que no permite esta acción."
    http_status = status.HTTP_409_CONFLICT


class CapturaInvalida(ErrorDominio):
    codigo = "CAPTURA_INVALIDA"
    mensaje = "Sube una foto JPG, PNG o WebP de hasta 5 MB."
    http_status = status.HTTP_422_UNPROCESSABLE_CONTENT


class LimiteCapturas(ErrorDominio):
    codigo = "LIMITE_CAPTURAS"
    mensaje = "Ya subiste 3 capturas para esta inscripción. Escríbenos por WhatsApp."
    http_status = status.HTTP_409_CONFLICT


class HorarioInvalido(ErrorDominio):
    codigo = "HORARIO_INVALIDO"
    mensaje = "El horario no corresponde a la franja de la inscripción o a los días del nivel."
    http_status = status.HTTP_422_UNPROCESSABLE_CONTENT


class NivelSinHorario(ErrorDominio):
    codigo = "NIVEL_SIN_HORARIO"
    mensaje = "Ese nivel no entrena en la franja elegida. Elige otro nivel u otra franja."
    http_status = status.HTTP_422_UNPROCESSABLE_CONTENT


class PeriodoInvalido(ErrorDominio):
    codigo = "PERIODO_INVALIDO"
    mensaje = "Las fechas del periodo no son válidas."
    http_status = status.HTTP_422_UNPROCESSABLE_CONTENT


class TarifaInvalida(ErrorDominio):
    codigo = "TARIFA_INVALIDA"
    mensaje = "No se puede registrar ese precio."
    http_status = status.HTTP_422_UNPROCESSABLE_CONTENT


class ReservaVencida(ErrorDominio):
    codigo = "RESERVA_VENCIDA"
    mensaje = "La reserva de cupo venció. Vuelve a inscribirte."
    http_status = status.HTTP_410_GONE


class CategoriaIncompatible(ErrorDominio):
    codigo = "CATEGORIA_INCOMPATIBLE"
    mensaje = "La franja elegida no corresponde a la categoría del alumno."
    http_status = status.HTTP_422_UNPROCESSABLE_CONTENT


class ConsentimientoNoCorresponde(ErrorDominio):
    """Un adulto acepta por sí mismo (titular); un menor, por su madre, padre o tutor."""

    codigo = "CONSENTIMIENTO_NO_CORRESPONDE"
    mensaje = (
        "El consentimiento no corresponde a la edad del alumno: si tiene 18 años o más se"
        " inscribe él mismo; si es menor, lo inscribe su madre, padre o tutor."
    )
    http_status = status.HTTP_422_UNPROCESSABLE_CONTENT


class PagoRechazado(ErrorDominio):
    codigo = "PAGO_RECHAZADO"
    mensaje = "El pago fue rechazado."
    http_status = status.HTTP_402_PAYMENT_REQUIRED


class CredencialesInvalidas(ErrorDominio):
    codigo = "CREDENCIALES_INVALIDAS"
    mensaje = "Correo o contraseña incorrectos."
    http_status = status.HTTP_401_UNAUTHORIZED


class NoAutenticado(ErrorDominio):
    codigo = "NO_AUTENTICADO"
    mensaje = "Inicia sesión para continuar."
    http_status = status.HTTP_401_UNAUTHORIZED


class CorreoYaRegistrado(ErrorDominio):
    codigo = "CORREO_YA_REGISTRADO"
    mensaje = "Ya existe una cuenta con ese correo."
    http_status = status.HTTP_409_CONFLICT


class NoAutorizado(ErrorDominio):
    codigo = "NO_AUTORIZADO"
    mensaje = "No tienes permiso para realizar esta acción."
    http_status = status.HTTP_403_FORBIDDEN


class DemasiadosIntentos(ErrorDominio):
    codigo = "DEMASIADOS_INTENTOS"
    mensaje = "Demasiados intentos. Espera un minuto y vuelve a intentarlo."
    http_status = status.HTTP_429_TOO_MANY_REQUESTS


class PagoNoDisponible(ErrorDominio):
    """Faltan las credenciales de Mercado Pago: no se cobra ni se acepta un webhook sin firma."""

    codigo = "PAGO_NO_DISPONIBLE"
    mensaje = "El pago en línea no está disponible por ahora. Comunícate con la academia."
    http_status = status.HTTP_503_SERVICE_UNAVAILABLE


class ErrorPasarela(ErrorDominio):
    """Mercado Pago no respondió o respondió algo inesperado."""

    codigo = "ERROR_PASARELA"
    mensaje = "No pudimos conectar con Mercado Pago. Inténtalo de nuevo en unos minutos."
    http_status = status.HTTP_502_BAD_GATEWAY


class FirmaInvalida(ErrorDominio):
    """El webhook no trae una firma válida: no se guarda ni se procesa nada."""

    codigo = "FIRMA_INVALIDA"
    mensaje = "La firma de la notificación no es válida."
    http_status = status.HTTP_401_UNAUTHORIZED


def _respuesta(http_status: int, codigo: str, mensaje: str, **extra: Any) -> JSONResponse:
    return JSONResponse(
        status_code=http_status, content={"codigo": codigo, "mensaje": mensaje, **extra}
    )


def registrar_manejadores(app: FastAPI) -> None:
    @app.exception_handler(ErrorDominio)
    async def _dominio(_: Request, exc: ErrorDominio) -> JSONResponse:
        return _respuesta(exc.http_status, exc.codigo, exc.mensaje)

    @app.exception_handler(RequestValidationError)
    async def _validacion(_: Request, exc: RequestValidationError) -> JSONResponse:
        detalle = [
            {"campo": ".".join(str(p) for p in e["loc"][1:]), "mensaje": e["msg"]}
            for e in exc.errors()
        ]
        return _respuesta(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "DATOS_INVALIDOS",
            "Revisa los datos enviados.",
            detalle=detalle,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        codigo = "NO_ENCONTRADO" if exc.status_code == 404 else "ERROR_HTTP"
        return _respuesta(exc.status_code, codigo, str(exc.detail))
