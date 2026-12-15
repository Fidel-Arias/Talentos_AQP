#!/usr/bin/env bash
# Despliegue automático en el VPS. Lo ejecuta GitHub Actions por SSH cuando un PR se
# fusiona en main y todo el CI pasa. En authorized_keys la llave queda restringida a
# este script (la ruta es la de tu VPS, ver docs/despliegue.md):
#   command="/opt/talentos/deploy/desplegar.sh",restrict ssh-ed25519 AAAA... despliegue
# El commit a desplegar llega en SSH_ORIGINAL_COMMAND. A mano:  deploy/desplegar.sh <sha-de-40-caracteres>
#
# Flujo: valida la entrada -> bloqueo -> revisa el repositorio -> (si solo cambió documentación,
# actualiza el código y termina) -> respaldo de la BD -> marca las imágenes actuales como
# ":anterior" -> actualiza el código -> build -> valida el Caddyfile -> levanta -> revisa la salud.
# Si algo falla vuelve atrás sola, salvo que la BD ya haya cambiado de migración (ver revertir).
# Sobrevive a una conexión SSH perdida: ignora HUP y PIPE y toda la salida se guarda también en
# .git/desplegar.log. Si el proceso muere a medio camino queda la marca .git/desplegando y el
# siguiente despliegue la detecta, vuelve a la versión anterior y reintenta (el HEAD de git no
# prueba que se desplegó).
# No imprime valores del .env. Códigos de salida: 0 bien, 1 fallo o rechazo, 2 entrada inválida.
#
# Todo está dentro de funciones y main se llama en la última línea: así git puede reemplazar
# este archivo en pleno despliegue sin que bash lea un archivo a medio cambiar.
set -euo pipefail

COMPOSE_ARCHIVO="docker-compose.prod.yml"
ESPERA_UP="${DESPLEGAR_ESPERA_UP:-300}"         # segundos que espera "up --wait"
ESPERA_ENTRE_INTENTOS="${DESPLEGAR_ESPERA:-5}"  # segundos entre revisiones de salud
INTENTOS_SALUD="${DESPLEGAR_INTENTOS:-24}"
ESPERA_BLOQUEO="${DESPLEGAR_ESPERA_LOCK:-900}"  # segundos que espera si hay otro despliegue

DIR=""
GITDIR=""
MARCA=""
TEE_PID=""
RECUPERANDO=0
MARCA_PREVIO=""
MARCA_REVISION=""
PREVIO=""
SHA=""
RESPALDO=""
CADDY_CAMBIO=0

# Compose consume la entrada estándar: siempre desde /dev/null.
dc() { docker compose -f "$COMPOSE_ARCHIVO" "$@" </dev/null; }

paso() { echo "==> $*"; }
aviso() { echo "$*" >&2; }

# Valor de una variable del .env sin cargar el archivo (hay valores con espacios).
# La salida va a la pantalla y, además, a .git/desplegar.log (modo 600). El script ignora HUP y PIPE
# (también tee): termina el despliegue aunque nadie lea. tee nace antes del bloqueo y no hereda su
# descriptor. Al salir se cierra la salida y se espera a tee, para que no se pierda el final.
iniciar_registro() {
  local registro="$GITDIR/desplegar.log"
  ( umask 077; : >> "$registro" )
  chmod 600 "$registro" 2>/dev/null || true
  trap '' HUP PIPE
  exec > >(trap '' HUP PIPE; exec tee -p -a "$registro") 2>&1
  TEE_PID=$!
  trap cerrar_registro EXIT
}

# shellcheck disable=SC2317,SC2329  # la invoca "trap ... EXIT" en iniciar_registro
cerrar_registro() {
  exec >&- 2>&-
  if [[ -n "$TEE_PID" ]]; then wait "$TEE_PID" 2>/dev/null || true; fi
}

# Marca de despliegue en curso: existe desde antes del merge hasta que el despliegue termina bien
# o la versión anterior queda restaurada del todo. Solo contiene sha y revisión (sin secretos).
escribir_marca() {
  ( umask 077; printf 'PREVIO=%s\nREVISION=%s\nSOLICITADO=%s\n' "$1" "$2" "$3" > "$MARCA.tmp" ) \
    && mv -f "$MARCA.tmp" "$MARCA"
}

quitar_marca() { rm -f "$MARCA"; }

# Lee y valida la marca sin ejecutarla ni cargarla. Falla si está dañada.
leer_marca() {
  local linea clave valor lineas=0 hay_previo=0 hay_revision=0 hay_solicitado=0
  while IFS= read -r linea || [[ -n "$linea" ]]; do
    lineas=$((lineas + 1))
    [[ "$linea" == *=* ]] || return 1
    clave="${linea%%=*}"
    valor="${linea#*=}"
    case "$clave" in
      PREVIO)
        [[ "$valor" =~ ^[0-9a-f]{40}$ ]] || return 1
        MARCA_PREVIO="$valor"; hay_previo=1 ;;
      REVISION)
        [[ "$valor" =~ ^[A-Za-z0-9_.-]{1,64}$ ]] || return 1
        MARCA_REVISION="$valor"; hay_revision=1 ;;
      SOLICITADO)
        [[ "$valor" =~ ^[0-9a-f]{40}$ ]] || return 1
        hay_solicitado=1 ;;
      *) return 1 ;;
    esac
  done < "$MARCA"
  (( lineas == 3 && hay_previo && hay_revision && hay_solicitado ))
}

leer_env() {
  { grep -m1 "^$1=" .env || true; } | cut -d= -f2- | tr -d '\r' | sed -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'\$/\1/"
}

# Migración actual de la base de datos (vacío si no se puede leer).
revision_bd() {
  # shellcheck disable=SC2016  # las variables las expande el sh del contenedor, no este script
  dc exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tA -c "select version_num from alembic_version"' \
    | tr -d '[:space:]'
}

# 0 si entre los dos commits solo cambió documentación (docs/, *.md, .github/).
solo_documentacion() {
  local archivo
  while IFS= read -r -d '' archivo; do
    case "$archivo" in
      docs/* | .github/* | *.md) ;;
      *) return 1 ;;
    esac
  done < <(git diff --no-renames --name-only -z "$1" "$2")
  return 0
}

respaldar() {
  local salida ultimas
  salida="$(DESTINO="$DIR/backups" sh deploy/backup.sh </dev/null)" || {
    aviso "El respaldo falló; no se toca nada."
    return 1
  }
  RESPALDO="$(printf '%s\n' "$salida" | sed -n 's/^Respaldo creado: //p' | tail -n 1)"
  if [[ -z "$RESPALDO" || ! -f "$RESPALDO" ]]; then
    aviso "El respaldo no dejó ningún archivo; no se toca nada."
    return 1
  fi
  chmod 600 "$RESPALDO"
  if ! gzip -t "$RESPALDO" 2>/dev/null; then
    aviso "El respaldo $RESPALDO no es un gzip válido; no se toca nada."
    return 1
  fi
  ultimas="$(gzip -dc "$RESPALDO" | tail -n 10)"
  if [[ "$ultimas" != *"PostgreSQL database dump complete"* ]]; then
    aviso "El respaldo $RESPALDO está incompleto (sin cierre de pg_dump); no se toca nada."
    return 1
  fi
  echo "Respaldo verificado: $RESPALDO"
}

marcar_imagenes_anteriores() {
  local servicio
  for servicio in api web; do
    docker image inspect "talentos-$servicio:latest" >/dev/null 2>&1 || {
      aviso "No existe la imagen talentos-$servicio:latest: no habría a qué volver. Usa deploy/instalar.sh primero."
      return 1
    }
  done
  for servicio in api web; do
    docker tag "talentos-$servicio:latest" "talentos-$servicio:anterior" || return 1
  done
}

restaurar_imagenes() {
  local servicio
  for servicio in api web; do
    docker tag "talentos-$servicio:anterior" "talentos-$servicio:latest" || return 1
  done
}

restaurar_codigo() { git reset -q --hard "$PREVIO"; }

# Valida el Caddyfile nuevo con la imagen web NUEVA. Solo pasa DOMINIO y ACME_EMAIL.
validar_caddy() {
  local dominio correo
  dominio="$(leer_env DOMINIO)"
  correo="$(leer_env ACME_EMAIL)"
  if [[ -z "$dominio" || -z "$correo" ]]; then
    aviso "Faltan DOMINIO o ACME_EMAIL en .env: no se puede validar el Caddyfile."
    return 1
  fi
  DOMINIO="$dominio" ACME_EMAIL="$correo" docker run --rm -e DOMINIO -e ACME_EMAIL \
    -v "$DIR/deploy/Caddyfile:/etc/caddy/Caddyfile:ro" --entrypoint caddy \
    talentos-web:latest validate --config /etc/caddy/Caddyfile </dev/null >/dev/null
}

# El Caddyfile es un archivo montado y git lo reemplaza con otro inodo: si cambió, web se recrea.
subir() {
  local -a extra=("$@")   # "--no-build" al revertir
  if (( CADDY_CAMBIO )); then
    dc up -d "${extra[@]}" --wait --wait-timeout "$ESPERA_UP" db api || return 1
    dc up -d "${extra[@]}" --wait --wait-timeout "$ESPERA_UP" --no-deps --force-recreate web || return 1
  else
    dc up -d "${extra[@]}" --wait --wait-timeout "$ESPERA_UP" || return 1
  fi
}

# La API responde {"estado":"ok"} y Caddy tiene su configuración cargada (API de administración interna).
verificar_salud() {
  local intento
  for ((intento = 1; intento <= INTENTOS_SALUD; intento++)); do
    # shellcheck disable=SC2016  # el código Python va entre comillas simples a propósito
    if dc exec -T api python -c 'import json,sys,urllib.request; d=json.load(urllib.request.urlopen("http://127.0.0.1:8000/api/v1/health",timeout=4)); sys.exit(0 if d.get("estado")=="ok" else 1)' >/dev/null 2>&1 \
      && dc exec -T web wget -q -O /dev/null http://127.0.0.1:2019/config/ >/dev/null 2>&1; then
      return 0
    fi
    sleep "$ESPERA_ENTRE_INTENTOS"
  done
  return 1
}

# Vuelve al código y las imágenes anteriores. Solo si la migración de la BD no cambió: la API
# anterior ejecuta "alembic upgrade head" al arrancar y fallaría con una revisión que no conoce.
revertir() {
  local antes="$1" despues
  despues="$(revision_bd 2>/dev/null || true)"
  if [[ -z "$despues" || "$despues" != "$antes" ]]; then
    aviso ""
    aviso "El despliegue falló y la base de datos ya cambió de migración (o no se pudo leer): NO se revierte."
    aviso "La API anterior no conoce la migración nueva y no arrancaría."
    aviso "  Código actual : $(git rev-parse --short HEAD) (antes: ${PREVIO:0:12})"
    aviso "  Migración     : antes '${antes}', ahora '${despues:-desconocida}'"
    aviso "  Respaldo      : $RESPALDO"
    aviso "La marca .git/desplegando se conserva: el próximo despliegue la detectará."
    aviso "Qué hacer: revisa 'docker compose -f $COMPOSE_ARCHIVO logs api' y publica una corrección"
    aviso "(nuevo PR a main). Para volver atrás de verdad, restaura el respaldo con un humano delante."
    return 0
  fi
  paso "Falló el despliegue: volviendo a la versión anterior (la base de datos no cambió)"
  restaurar_codigo || aviso "No se pudo restaurar el código."
  restaurar_imagenes || aviso "No se pudieron restaurar las imágenes."
  if subir --no-build && verificar_salud; then
    quitar_marca
    aviso "Versión anterior restaurada (${PREVIO:0:12}) y funcionando. Despliegue revertido."
  else
    aviso "CRÍTICO: no se pudo restaurar la versión anterior. Revisa el VPS ya."
    aviso "Respaldo: $RESPALDO"
    aviso "La marca .git/desplegando se conserva."
  fi
}

main() {
  local entrada
  if [[ -n "${SSH_ORIGINAL_COMMAND+x}" ]]; then
    entrada="$SSH_ORIGINAL_COMMAND"
  else
    entrada="${1-}"
  fi
  if [[ ${#entrada} -ne 40 || ! "$entrada" =~ ^[0-9a-f]{40}$ ]]; then
    aviso "Rechazado: se espera un commit de 40 caracteres hexadecimales en minúscula."
    return 2
  fi
  SHA="$entrada"

  DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
  cd "$DIR"
  export GIT_TERMINAL_PROMPT=0
  export GIT_SSH_COMMAND="${GIT_SSH_COMMAND:-ssh -o BatchMode=yes}"
  GITDIR="$(git rev-parse --absolute-git-dir)"
  MARCA="$GITDIR/desplegando"
  iniciar_registro

  # Dos despliegues nunca se solapan.
  command -v flock >/dev/null 2>&1 || { aviso "Falta flock (paquete util-linux)."; return 1; }
  exec 9>"$GITDIR/desplegar.lock"
  if ! flock -w "$ESPERA_BLOQUEO" 9; then
    aviso "Hay otro despliegue en curso y no terminó a tiempo. Reintenta luego."
    return 1
  fi

  paso "Despliegue de ${SHA:0:12}"
  if [[ -e "$MARCA" ]] && ! leer_marca; then
    aviso "Rechazado: la marca de despliegue $MARCA está dañada. No se toca nada."
    aviso "Revisa el estado del VPS a mano y bórrala solo cuando sepas qué versión corre."
    return 1
  fi
  local rama
  rama="$(git symbolic-ref --short -q HEAD || true)"
  if [[ "$rama" != "main" ]]; then
    aviso "Rechazado: el proyecto no está en la rama main (está en '${rama:-HEAD suelto}')."
    return 1
  fi
  if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
    aviso "Rechazado: hay cambios sin confirmar en archivos con seguimiento. Resuélvelos a mano."
    return 1
  fi

  git fetch -q origin main || { aviso "No se pudo traer origin/main."; return 1; }
  if ! git cat-file -e "${SHA}^{commit}" 2>/dev/null || ! git merge-base --is-ancestor "$SHA" origin/main; then
    aviso "Rechazado: el commit no pertenece a main."
    return 1
  fi

  local revision_antes servicio
  if [[ -n "$MARCA_PREVIO" ]]; then
    # El despliegue anterior no terminó: HEAD no prueba qué corre. Se parte de la versión que
    # había ANTES de ese despliegue (la de la marca), no de la actual.
    if ! git cat-file -e "${MARCA_PREVIO}^{commit}" 2>/dev/null \
      || [[ "$SHA" == "$MARCA_PREVIO" ]] \
      || ! git merge-base --is-ancestor "$MARCA_PREVIO" "$SHA"; then
      aviso "Rechazado: hay un despliegue sin terminar y el commit pedido es el mismo, más antiguo o de otra historia que la versión anterior (${MARCA_PREVIO:0:12})."
      aviso "Pide un commit más nuevo de main, o arregla el VPS a mano y borra $MARCA."
      return 1
    fi
    for servicio in api web; do
      docker image inspect "talentos-$servicio:anterior" >/dev/null 2>&1 || {
        aviso "Falta la imagen talentos-$servicio:anterior: no se puede recuperar el despliegue sin terminar. No se toca nada."
        return 1
      }
    done
    paso "El despliegue anterior no terminó: se vuelve a ${MARCA_PREVIO:0:12} y se reintenta"
    PREVIO="$MARCA_PREVIO"
    revision_antes="$MARCA_REVISION"
    RECUPERANDO=1
    CADDY_CAMBIO=1   # web pudo recrearse (o no) con otro Caddyfile: se fuerza su recreación
    # :latest puede ser un build a medias: se restaura desde :anterior y NO se vuelve a marcar.
    restaurar_codigo || { aviso "No se pudo restaurar el código."; return 1; }
    restaurar_imagenes || { aviso "No se pudieron restaurar las imágenes."; return 1; }
  else
    PREVIO="$(git rev-parse HEAD)"
    if git merge-base --is-ancestor "$SHA" HEAD; then
      echo "El commit ${SHA:0:12} ya está desplegado (o es anterior al desplegado ${PREVIO:0:12}): nada que hacer."
      return 0
    fi
    if ! git merge-base --is-ancestor HEAD "$SHA"; then
      aviso "Rechazado: el código del VPS no es ancestro del commit pedido (historia distinta)."
      return 1
    fi
    if solo_documentacion "$PREVIO" "$SHA"; then
      git merge -q --ff-only "$SHA"
      echo "Cambio solo de documentación: código actualizado a ${SHA:0:12}, sin reconstruir ni reiniciar."
      return 0
    fi
  fi
  if ! git diff --quiet "$PREVIO" "$SHA" -- deploy/Caddyfile; then CADDY_CAMBIO=1; fi

  paso "Respaldo de la base de datos"
  respaldar || return 1
  if (( ! RECUPERANDO )); then
    revision_antes="$(revision_bd)" || true
    if [[ -z "$revision_antes" ]]; then
      aviso "No se pudo leer la migración actual de la BD: no se toca nada."
      return 1
    fi
    paso "Imágenes actuales -> :anterior"
    marcar_imagenes_anteriores || return 1
    escribir_marca "$PREVIO" "$revision_antes" "$SHA" || { aviso "No se pudo escribir la marca de despliegue."; return 1; }
  fi

  paso "Actualizando el código a ${SHA:0:12}"
  if ! git merge -q --ff-only "$SHA"; then
    aviso "No se pudo avanzar el código."
    if (( ! RECUPERANDO )); then quitar_marca; fi
    return 1
  fi

  paso "Configuración, build y Caddyfile"
  local fallo=""
  dc config -q >/dev/null || fallo="La configuración de compose no es válida."
  if [[ -z "$fallo" ]]; then dc build || fallo="El build falló."; fi
  if [[ -z "$fallo" ]]; then validar_caddy || fallo="El Caddyfile nuevo no es válido."; fi
  if [[ -n "$fallo" ]]; then
    aviso "$fallo Se restaura el código anterior; los servicios siguen corriendo la versión anterior."
    local restaurado=1
    restaurar_codigo || { restaurado=0; aviso "No se pudo restaurar el código."; }
    restaurar_imagenes || { restaurado=0; aviso "No se pudieron restaurar las imágenes."; }
    # Tras recuperar un despliegue sin terminar no se sabe qué corre: la marca se conserva.
    if (( restaurado && ! RECUPERANDO )); then quitar_marca; fi
    return 1
  fi

  paso "Levantando los servicios"
  if ! subir || ! verificar_salud; then
    revertir "$revision_antes"
    return 1
  fi

  quitar_marca
  docker image prune -f >/dev/null 2>&1 || true
  echo "Desplegado: $SHA"
  echo "Respaldo previo: $RESPALDO"
}

main "$@"; exit $?
