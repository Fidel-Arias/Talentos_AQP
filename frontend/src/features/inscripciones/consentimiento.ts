// Texto del consentimiento de datos personales (Ley 29733). La versión se envía con
// la inscripción y el backend guarda su huella (consentimientos.version y texto_sha256).
// ⚠️ Texto provisional: lo debe revisar la academia antes de producción.

export const VERSION_CONSENTIMIENTO = '2027-01'

export const TEXTO_CONSENTIMIENTO = `Talentos AQP tratará los datos personales del alumno (nombres, apellidos, DNI, fecha de nacimiento y sexo) y los del apoderado (nombres, correo y celular) solo para gestionar la inscripción, la matrícula, los pagos, el carnet y la comunicación con la familia, conforme a la Ley N.° 29733, Ley de Protección de Datos Personales, y su reglamento.

Los datos no se comparten con terceros, salvo con Mercado Pago para procesar el pago. Se conservan mientras el alumno esté inscrito y luego el tiempo que exija la ley.

Como representante legal del menor, puede ejercer sus derechos de acceso, rectificación, cancelación y oposición escribiendo a la academia, y retirar este consentimiento en cualquier momento.`

// Mayores de 18 (Varones 18+): aceptan ellos mismos, como titulares de sus datos.
export const VERSION_CONSENTIMIENTO_ADULTO = '2027-01-A'

export const TEXTO_CONSENTIMIENTO_ADULTO = `Talentos AQP tratará mis datos personales (nombres, apellidos, DNI, fecha de nacimiento, sexo, correo y celular) solo para gestionar mi inscripción, la matrícula, los pagos, el carnet y la comunicación conmigo, conforme a la Ley N.° 29733, Ley de Protección de Datos Personales, y su reglamento.

Los datos no se comparten con terceros, salvo con Mercado Pago para procesar el pago. Se conservan mientras esté inscrito y luego el tiempo que exija la ley.

Como titular de los datos, puedo ejercer mis derechos de acceso, rectificación, cancelación y oposición escribiendo a la academia, y retirar este consentimiento en cualquier momento.`
