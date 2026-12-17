# Despliegue en producción (VPS) — talentosaqp.pe

Todo corre con Docker Compose en un solo VPS (2 núcleos / 4 GB alcanza):

| Servicio | Imagen | Qué hace | Puertos públicos |
|---|---|---|---|
| `web` | `frontend/Dockerfile.prod` (Caddy) | Sirve el frontend compilado, hace proxy de `/api/*` a la API y saca el certificado HTTPS de Let's Encrypt solo | 80, 443 |
| `api` | `backend/Dockerfile.prod` (FastAPI + uvicorn) | Aplica migraciones al arrancar y atiende la API | ninguno |
| `db` | `postgres:16-alpine` | Base de datos (volumen `db_data`) | ninguno |

Archivos: `docker-compose.prod.yml`, `deploy/Caddyfile`, `docker.env.example`, `deploy/instalar.sh`, `deploy/backup.sh`.

## Vía rápida

Con el DNS ya apuntando al VPS y el proyecto en `/opt/talentos`:

```bash
cd /opt/talentos && sh deploy/instalar.sh
```

El script instala Docker, abre el firewall, crea `.env` con la contraseña de BD y `JWT_SECRET` aleatorios (solo pide el correo para Let's Encrypt), revisa el DNS y levanta todo. Luego completa las claves de Mercado Pago en `.env` y crea el admin (paso 7). Los pasos manuales equivalentes están abajo.

## 1. DNS (en el panel donde compraste el dominio)

Crea dos registros **A** apuntando a la IP pública del VPS:

- `talentosaqp.pe` → IP del VPS
- `www.talentosaqp.pe` → IP del VPS

Verifica con `dig +short talentosaqp.pe` antes de seguir: Let's Encrypt falla si el DNS aún no apunta al VPS.

## 2. Preparar el VPS (Ubuntu/Debian, una sola vez)

```bash
# Docker + Compose
curl -fsSL https://get.docker.com | sh

# Firewall: SSH, HTTP y HTTPS
ufw allow OpenSSH && ufw allow 80/tcp && ufw allow 443/tcp && ufw allow 443/udp && ufw enable
```

## 3. Subir el proyecto

Con Git (recomendado, para actualizar después con `git pull`):

```bash
git clone -b main git@github.com:Fidel-Arias/Talentos_AQP.git /opt/talentos
```

O sube el zip desde tu PC y descomprímelo:

```bash
# En tu PC
scp talentos-aqp-produccion.zip root@IP_DEL_VPS:/opt/
# En el VPS
apt-get update && apt-get install -y unzip
cd /opt && unzip talentos-aqp-produccion.zip   # crea /opt/talentos
```

## 4. Configurar `.env`

```bash
cd /opt/talentos
cp docker.env.example .env
nano .env
```

Completa como mínimo:

- `ACME_EMAIL`: correo para avisos de Let's Encrypt.
- `POSTGRES_PASSWORD`: `openssl rand -hex 24` (solo letras y números).
- `JWT_SECRET`: `openssl rand -base64 48`.
- `MP_ACCESS_TOKEN`, `MP_WEBHOOK_SECRET`: credenciales de producción de Mercado Pago (paso 8). `MP_PUBLIC_KEY` no se usa con Checkout Pro; queda para Bricks (VG-15).
- `PAGO_TITULAR`, `PAGO_YAPE`, `PAGO_BANCO`, `PAGO_CUENTA`, `PAGO_CCI`: a dónde yapea o transfiere el apoderado (RF-11). Se muestran en Mis inscripciones junto al botón de pago. Los que queden vacíos no se muestran. Después de cambiarlos: `docker compose -f docker-compose.prod.yml up -d api`.
- `CONTACTO_WHATSAPP`: WhatsApp de atención, con código de país y sin signos (`51` y los 9 dígitos). Es público: sale en el pie, junto a los datos de pago y en los avisos. Vacío o mal escrito = no se muestra. Se aplica igual que los `PAGO_*`.

`chmod 600 .env` para que solo root lo lea.

## 5. Levantar

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml ps        # api y db deben salir "healthy"
docker compose -f docker-compose.prod.yml logs -f web   # ver cómo Caddy obtiene el certificado
```

Prueba: `https://talentosaqp.pe` abre la web y `https://talentosaqp.pe/api/v1/health` responde `{"estado":"ok"}`.

## 6. Cargar el periodo de inscripciones

Sin periodo, la web muestra "No pudimos cargar los horarios" (la API responde 404 en `/api/v1/inscripciones/oferta`). `deploy/instalar.sh` ya lo hace; a mano:

```bash
docker compose -f docker-compose.prod.yml exec api python -m app.modules.inscripciones.cargar_periodo
```

Crea el periodo 2027 (4-ene, inicio de las clases de verano, a 20-dic, con inscripciones abiertas). Si el periodo ya existe no lo modifica: las fechas, la apertura de inscripciones y la duración de la reserva se corrigen desde el **panel admin, pestaña Periodo**, sin SQL. La reserva se crea en 2880 minutos (48 horas). **Mientras se cobre por Yape o transferencia, no la bajes:** el pago cuenta cuando la academia lo registra. Al cambiar el inicio de clases, las inscripciones activas pasan al nuevo primer día.

## 7. Crear el primer admin

```bash
docker compose -f docker-compose.prod.yml exec api \
  python -m app.modules.auth.crear_admin --correo admin@talentosaqp.pe --nombres "Nombre" --apellidos "Apellido"
```

La contraseña se pide por consola.

## 8. Cobro con Yape (vigente)

Desde el 15-dic-2026 se cobra solo con Yape (C-17).

1. En el `.env` completa `PAGO_TITULAR` y `PAGO_YAPE`, y deja **vacíos** `MP_ACCESS_TOKEN` y `MP_WEBHOOK_SECRET`.
2. Guarda el código QR en `frontend/src/assets/yape/qr.png` (recortado, cuadrado, con margen blanco) y súbelo por PR. Se publica con el despliegue. Mientras falte, la web muestra el espacio reservado y el número.
3. Antes de abrir, escanea el QR **desde la web publicada** con otro celular y comprueba que el nombre coincida con `PAGO_TITULAR`.
4. Verifica en Periodo que el plazo para revisar el pago esté en 2880 minutos (48 horas, el máximo). La familia paga el mismo día de la reserva; con la captura subida, el cupo se guarda ese plazo hasta que la academia registre el pago.

### Reactivar el pago en línea (Mercado Pago, apagado)

El pago en línea se activa solo cuando `MP_ACCESS_TOKEN` y `MP_WEBHOOK_SECRET` están completos. Mientras falte alguno, la web oculta el botón "Pagar" y muestra los datos de Yape y transferencia.

1. En [Tus integraciones](https://www.mercadopago.com.pe/developers/panel/app), con la cuenta **de la academia** (no la de un integrante), abre o crea la aplicación de Checkout Pro.
2. En **Webhooks > Configurar notificaciones**, modo productivo, registra esta URL y marca solo el evento **Pagos**:

   `https://talentosaqp.pe/api/v1/webhooks/mercadopago`

3. Copia la **clave secreta** del webhook en `MP_WEBHOOK_SECRET` y el **Access Token** de producción en `MP_ACCESS_TOKEN`, dentro del `.env` del VPS.
4. Aplica los cambios: `docker compose -f docker-compose.prod.yml up -d`.
5. Haz una prueba con un pago real pequeño antes de anunciar el sitio y revisa que la inscripción pase a "Pagado, falta examen".

Sin el webhook, las familias pagan pero la matrícula **no** se confirma. Las URL de retorno salen de `DOMINIO`.

**Respaldo si el webhook falla.** La preferencia de pago ahora envía `notification_url` (solo con `DOMINIO` en https), y la web verifica el pago por su cuenta: la página a la que vuelve la familia consulta a Mercado Pago al llegar y cada ~12 s, y Mis inscripciones tiene el botón **Ya pagué: actualizar estado**. Así, un webhook perdido ya no deja una matrícula pagada como pendiente. Aun así, **mantén el webhook configurado en el panel**: es la vía principal y cubre a quien cierra la ventana antes de volver.

### Probar con credenciales de prueba

> ⚠️ Con credenciales de prueba en producción, cualquiera puede matricularse gratis con una tarjeta de prueba. Antes de empezar, desmarca **Inscripciones abiertas** en el panel. Al terminar, vacía `MP_ACCESS_TOKEN` y aplica el cambio.

1. Registra la misma URL en la pestaña **Modo de prueba** del webhook: cada modo tiene la suya.
2. Usa **Simular notificación**. Debe responder 200.
3. Paga desde una ventana de incógnito, con un correo distinto al de la cuenta que cobra. Usa una [tarjeta de prueba](https://www.mercadopago.com.pe/developers/es/docs/your-integrations/test/cards), el titular `APRO` y el documento `123456789`. El titular decide el resultado: `APRO` aprueba, `OTHE` rechaza y `CONT` deja el pago pendiente.

| Respuesta del webhook | Qué revisar |
|---|---|
| 200 | Aviso recibido. **No** significa que el pago se aprobó |
| 401 | `MP_WEBHOOK_SECRET` no es la clave secreta de esa aplicación |
| 404, 307 o 308 | La URL: sin `http`, sin `www` y sin barra final |
| 502 | Si el aviso no aparece en `docker compose -f docker-compose.prod.yml logs api`, la URL es incorrecta. Si aparece, falló la consulta a Mercado Pago |
| 503 | Falta `MP_ACCESS_TOKEN` o `MP_WEBHOOK_SECRET` |

**Pago aprobado en Mercado Pago pero la inscripción sigue pendiente.** Pide a la familia pulsar **Ya pagué: actualizar estado** en Mis inscripciones. Si no cambia, revisa `docker compose -f docker-compose.prod.yml logs api | grep -i webhook`: un 401 indica `MP_WEBHOOK_SECRET` incorrecto. Comprueba también que la URL del panel sea exactamente `https://talentosaqp.pe/api/v1/webhooks/mercadopago`: con `www` responde 301 y Mercado Pago no sigue redirecciones.

El correo que pide el formulario de pago lo usa Mercado Pago para enviar su propio comprobante. El sistema todavía no envía correos (VG-27).

## Despliegue automático

Al **mezclar** un PR en `main`, GitHub Actions corre la CI y, si todo pasa, ordena al VPS desplegar ese commit exacto. Abrir un PR no despliega nada.

```mermaid
flowchart LR
  PR["PR a main"] --> CI1["CI"] --> M["Revisión y merge"] --> CI2["CI en main"] --> D["GitHub avisa al VPS"] --> V["deploy/desplegar.sh"]
  V --> R["Respaldo verificado"] --> B["Build y validación"] --> U["Levantar y revisar salud"]
  U -->|falla| X["Vuelve a la versión anterior"]
```

Qué hace `deploy/desplegar.sh` en el VPS:
- Acepta solo un commit que pertenezca a `main`, y nunca dos despliegues a la vez.
- Respalda la base y verifica el respaldo **antes** de tocar nada.
- Si falla el build o la validación, el sitio sigue con la versión que tenía.
- Si falla al levantar, vuelve solo a la versión anterior. **Excepción:** si la base ya cambió de migración, se detiene, porque la versión anterior no arrancaría. El mensaje indica el respaldo que corresponde.
- Si solo cambian documentos, actualiza el código sin reiniciar.

**Variables nuevas del `.env`:** añádelas en el VPS antes de mezclar el PR que las necesita. El despliegue no toca ese archivo.

### Activarlo (una sola vez)

1. Crea una clave SSH solo para esto, sin contraseña.
2. En el VPS, añade su parte pública a `~/.ssh/authorized_keys` en una sola línea, limitada al despliegue:

   ```text
   command="/opt/talentos/deploy/desplegar.sh",restrict ssh-ed25519 AAAA... github-actions-despliegue
   ```

   Con esa línea, la clave no abre una terminal ni puede leer archivos: solo pide un despliegue.
3. En GitHub, **Settings > Secrets and variables > Actions**, crea:

   | Secreto | Valor |
   |---|---|
   | `VPS_HOST` | IP del VPS |
   | `VPS_USER` | Usuario del VPS |
   | `VPS_SSH_KEY` | Clave **privada** completa |
   | `VPS_KNOWN_HOSTS` | Huella del servidor: la línea `IP ssh-ed25519 AAAA...` de un `known_hosts` de confianza |

4. Borra la copia local de la clave privada.

Mientras falte algún secreto, la CI termina en verde y avisa que no desplegó. Para desactivarlo, borra el secreto `VPS_SSH_KEY` y la línea de `authorized_keys`.

> Cualquier cambio que llegue a `main` se despliega. Protege la rama en GitHub para que exija un PR con aprobación y la CI en verde.

### Si un despliegue falla

1. Lee el trabajo `desplegar` en la pestaña **Actions**. En el VPS queda el registro completo en `/opt/talentos/.git/desplegar.log`.
2. Para reintentar el mismo commit, usa **Re-run failed jobs**.
3. Para volver atrás un cambio ya desplegado, revierte el PR en GitHub (**Revert**) y mezcla ese nuevo PR.

## Actualizar a mano

```bash
cd /opt/talentos
git pull
docker compose -f docker-compose.prod.yml up -d --build
docker image prune -f
```

Las migraciones de Alembic se aplican solas al arrancar la API.

## Respaldos

```bash
sh deploy/backup.sh          # deja backups/talentos-AAAAMMDD-HHMMSS.sql.gz
```

Programa uno diario con `crontab -e`:

```
0 3 * * * cd /opt/talentos && sh deploy/backup.sh >> /var/log/talentos-backup.log 2>&1
```

Antes de programarlo, protege la carpeta, porque los respaldos contienen datos personales de menores: `install -d -m 700 backups`.

El script no cifra los respaldos ni borra los antiguos. Copia los respaldos fuera del VPS con regularidad. Para restaurar uno:

```bash
gunzip -c backups/ARCHIVO.sql.gz | docker compose -f docker-compose.prod.yml exec -T db \
  sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

## Verificar un despliegue

```bash
cd /opt/talentos
git log --oneline -1                                          # debe ser el último commit de main
docker compose -f docker-compose.prod.yml ps                  # api y db "healthy"
docker compose -f docker-compose.prod.yml exec api alembic current   # debe decir (head)
ls -lh backups && crontab -l                                  # respaldo reciente y tarea diaria
```

Si cambió `deploy/Caddyfile`, compruébalo y reinicia `web`, porque Caddy no recarga el archivo solo:

```bash
docker compose -f docker-compose.prod.yml exec web caddy validate --config /etc/caddy/Caddyfile
docker compose -f docker-compose.prod.yml restart web
```

Desde fuera: `https://talentosaqp.pe/api/v1/health` responde `{"estado":"ok"}` y la portada muestra los precios vigentes.

**Acceso al servidor:** SSH escucha en el puerto **40** (`ssh -p 40`, `scp -P 40`); un servidor recién instalado empieza en el 22. Si cambia, actualiza también el `-p` de `.github/workflows/ci.yml`. Usa claves SSH personales; la contraseña está desactivada. Nunca compartas la contraseña de root por chat ni la guardes en el repositorio; si se expone, cámbiala con `passwd`.

## Notas

- **No borres el volumen `caddy_data`**: guarda los certificados. Si se pierde, Caddy los pide de nuevo, pero Let's Encrypt limita cuántos se emiten por semana.
- `docker compose down -v` borra también la base de datos. Usa `down` sin `-v`.
- La API corre en un solo proceso a propósito: el limitador de intentos de login vive en memoria.
- La documentación interactiva (`/api/docs`) está apagada en producción.
- Logs: `docker compose -f docker-compose.prod.yml logs --tail 100 api` (rotan solos, 5 archivos de 10 MB por servicio).
