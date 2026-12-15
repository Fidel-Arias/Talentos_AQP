/** Guarda un archivo descargado con la sesión (PDF del comprobante, CSV del panel admin). */
export function guardarArchivo(archivo: Blob, nombre: string) {
  const url = URL.createObjectURL(archivo)
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = nombre
  document.body.append(enlace)
  enlace.click()
  enlace.remove()
  // Se libera después: algunos navegadores móviles leen la URL tras el clic.
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}
