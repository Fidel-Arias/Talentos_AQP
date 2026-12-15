#!/usr/bin/env bash
# Pruebas de deploy/desplegar.sh.
# Ejecutan el script real en una carpeta temporal, con repositorios git reales
# (un origen "bare", un clon "dev" para publicar y el clon "proyecto" que hace de VPS)
# y con `docker` y `curl` falsos al inicio del PATH que registran lo que se les pide
# y pueden fallar a pedido. No tocan Docker, la red ni ningún servidor.
# Uso:  bash deploy/tests/desplegar.test.sh [nombre_de_prueba ...]
# Código 77 dentro de una prueba = omitida (solo si falta flock y no se está en CI).
# shellcheck disable=SC2317,SC2329  # las funciones t_* se invocan de forma indirecta (declare -F)
set -u

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SHA_FALSO="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"

# ---------------------------------------------------------------------------
# Preparación del entorno de cada prueba
# ---------------------------------------------------------------------------

crear_docker_falso() {
  mkdir -p "$T/bin" "$T/fake"
  echo rev1 > "$T/fake/rev"
  : > "$T/fake/llamadas.log"
  cat > "$T/bin/docker" <<'FAKE'
#!/usr/bin/env bash
# docker falso: registra las llamadas y falla según las variables FAKE_*.
d="$FAKE_DIR"
echo "docker $*" >> "$d/llamadas.log"
cabeza="$(git rev-parse HEAD 2>/dev/null || echo ninguna)"
ev() { echo "EVENTO $1 head=$cabeza" >> "$d/llamadas.log"; }
case "${1-}" in
  compose)
    shift
    if [[ "${1-}" == "-f" ]]; then shift 2; fi
    sub="${1-}"; shift
    todos="$*"
    case "$sub" in
      config)
        [[ "${FAKE_CONFIG_FALLA-}" == 1 ]] && exit 1
        exit 0 ;;
      build)
        ev build
        [[ "${FAKE_MATAR_EN-}" == build ]] && kill -9 "$PPID"
        [[ "${FAKE_HUP_EN-}" == build ]] && kill -HUP "$PPID"
        if [[ "${FAKE_BUILD_FALLA-}" == 1 ]]; then echo "fallo de build simulado" >&2; exit 1; fi
        exit 0 ;;
      up)
        ev up
        if [[ "${FAKE_UP_FALLA-}" == 1 && ! -e "$d/revertido" ]]; then exit 1; fi
        if [[ "${FAKE_MIGRA-}" == 1 && ! -e "$d/revertido" ]]; then echo rev2 > "$d/rev"; fi
        [[ "${FAKE_MATAR_EN-}" == up ]] && kill -9 "$PPID"
        exit 0 ;;
      exec)
        case "$todos" in
          *pg_dump*)
            ev respaldo
            if [[ "${FAKE_BACKUP_INVALIDO-}" == 1 ]]; then
              echo "-- dump truncado"
            else
              printf -- '--\n-- PostgreSQL database dump\n--\nSELECT 1;\n--\n-- PostgreSQL database dump complete\n--\n'
            fi
            exit 0 ;;
          *alembic_version*) cat "$d/rev"; exit 0 ;;
          *api/v1/health*)
            if [[ "${FAKE_SALUD-}" == "siempre" ]]; then exit 1; fi
            if [[ "${FAKE_SALUD-}" == "falla" && ! -e "$d/revertido" ]]; then exit 1; fi
            exit 0 ;;
          *2019*) exit 0 ;;
        esac
        exit 0 ;;
    esac
    exit 0 ;;
  tag)
    ev tag
    [[ "${2-}" == *:anterior ]] && touch "$d/revertido"
    exit 0 ;;
  run)
    ev validar
    if [[ -z "${DOMINIO-}" || -z "${ACME_EMAIL-}" || -n "${POSTGRES_PASSWORD+x}" ]]; then
      echo "ENV_CADDY_MAL" >> "$d/llamadas.log"; exit 1
    fi
    echo "ENV_CADDY_OK" >> "$d/llamadas.log"
    if [[ "${FAKE_CADDY_INVALIDO-}" == 1 ]]; then echo "Caddyfile invalido (simulado)" >&2; exit 1; fi
    exit 0 ;;
  image)
    case "${2-}" in
      prune) ev prune ;;
    esac
    exit 0 ;;
esac
exit 0
FAKE
  cat > "$T/bin/curl" <<'FAKE'
#!/usr/bin/env bash
echo "curl $*" >> "$FAKE_DIR/llamadas.log"
echo '{"estado":"ok"}'
FAKE
  chmod +x "$T/bin/docker" "$T/bin/curl"
  # Sin flock (Git Bash) se usa un sustituto que siempre concede el bloqueo, para poder
  # probar el resto. La prueba del bloqueo se omite en ese caso; en CI flock es el real.
  if ! command -v flock >/dev/null 2>&1; then
    printf '#!/usr/bin/env bash\nexit 0\n' > "$T/bin/flock"
    chmod +x "$T/bin/flock"
  fi
}

# Crea origen.git, dev (para publicar) y proyecto (el "VPS") en el commit inicial.
setup() {
  T="$(mktemp -d)"
  trap 'rm -rf "$T"' EXIT
  export GIT_CONFIG_GLOBAL="$T/gitconfig" GIT_CONFIG_NOSYSTEM=1
  printf '[core]\n\tautocrlf = false\n[user]\n\tname = prueba\n\temail = prueba@example.com\n[init]\n\tdefaultBranch = main\n' > "$GIT_CONFIG_GLOBAL"
  unset SSH_ORIGINAL_COMMAND POSTGRES_PASSWORD DOMINIO ACME_EMAIL
  unset FAKE_CONFIG_FALLA FAKE_BUILD_FALLA FAKE_UP_FALLA FAKE_MIGRA FAKE_SALUD FAKE_BACKUP_INVALIDO FAKE_CADDY_INVALIDO FAKE_MATAR_EN FAKE_HUP_EN DESPLEGAR_ESPERA_LOCK
  crear_docker_falso

  git init -q --bare "$T/origen.git"
  git clone -q "$T/origen.git" "$T/dev" 2>/dev/null
  (
    cd "$T/dev" || exit 1
    git checkout -q -b main
    mkdir -p deploy docs backend frontend
    cp "$RAIZ/deploy/backup.sh" deploy/backup.sh
    cp "$RAIZ/deploy/desplegar.sh" deploy/desplegar.sh 2>/dev/null || echo "# falta desplegar.sh" > deploy/desplegar.sh
    echo "servicios: {}" > docker-compose.prod.yml
    echo "caddy v1" > deploy/Caddyfile
    printf '.env\nbackups/\n' > .gitignore
    echo "# inicio" > README.md
    echo "guia v1" > docs/guia.md
    echo "print(1)" > backend/app.py
    echo "export {}" > frontend/a.ts
    git add -A && git commit -q -m "inicio"
    git push -q -u origin main 2>/dev/null
  )
  INICIAL="$(git -C "$T/dev" rev-parse HEAD)"
  git clone -q "$T/origen.git" "$T/proyecto" 2>/dev/null
  chmod +x "$T/proyecto/deploy/desplegar.sh"
  cat > "$T/proyecto/.env" <<'ENV'
DOMINIO=academia-prueba.test
ACME_EMAIL=secreto-correo@prueba.test
POSTGRES_USER=usuariodb
POSTGRES_PASSWORD=clave-ultra-secreta-123
PAGO_TITULAR=Juan Perez Quispe
ENV
}

# nuevo_commit archivo contenido  -> publica en origin/main y deja el sha en $NUEVO
nuevo_commit() {
  (
    cd "$T/dev" || exit 1
    mkdir -p "$(dirname "$1")"
    printf '%s\n' "$2" > "$1"
    git add -A && git commit -q -m "cambio $1"
    git push -q origin main 2>/dev/null
  )
  NUEVO="$(git -C "$T/dev" rev-parse HEAD)"
}

# Ejecuta el script real. correr_ssh = como comando forzado; correr_mano = con $1.
correr_ssh() {
  SALIDA="$(cd "$T" && env SSH_ORIGINAL_COMMAND="$1" PATH="$T/bin:$PATH" FAKE_DIR="$T/fake" \
    DESPLEGAR_ESPERA=0 DESPLEGAR_INTENTOS=3 bash "$T/proyecto/deploy/desplegar.sh" 2>&1)"
  CODIGO=$?
}
correr_mano() {
  SALIDA="$(cd "$T" && env -u SSH_ORIGINAL_COMMAND PATH="$T/bin:$PATH" FAKE_DIR="$T/fake" \
    DESPLEGAR_ESPERA=0 DESPLEGAR_INTENTOS=3 bash "$T/proyecto/deploy/desplegar.sh" "$@" 2>&1)"
  CODIGO=$?
}

# ---------------------------------------------------------------------------
# Aserciones (cada prueba corre en su subshell: fallar = salir con 1)
# ---------------------------------------------------------------------------

fallar() { echo "  $*" >&2; echo "  --- salida del script (código ${CODIGO-?}) ---" >&2; printf '%s\n' "${SALIDA-}" | sed 's/^/  | /' >&2; exit 1; }
codigo_es() { [[ "$CODIGO" == "$1" ]] || fallar "se esperaba código $1 y fue $CODIGO"; }
salida_tiene() { [[ "$SALIDA" == *"$1"* ]] || fallar "la salida no contiene: $1"; }
head_proyecto() { git -C "$T/proyecto" rev-parse HEAD; }
head_es() { [[ "$(head_proyecto)" == "$1" ]] || fallar "HEAD del proyecto es $(head_proyecto), se esperaba $1"; }
log() { cat "$T/fake/llamadas.log"; }
log_tiene() { log | grep -qF -- "$1" || fallar "el registro de docker no contiene: $1"; }
log_no_tiene() { if log | grep -qF -- "$1"; then fallar "el registro de docker no debía contener: $1"; fi; }
sin_docker() { [[ ! -s "$T/fake/llamadas.log" ]] || fallar "no debía llamarse a docker: $(log | head -3)"; }
GITDIR() { echo "$T/proyecto/.git"; }
con_marca() { [[ -f "$(GITDIR)/desplegando" ]] || fallar "debía existir .git/desplegando"; }
sin_marca() { [[ ! -e "$(GITDIR)/desplegando" ]] || fallar "no debía existir .git/desplegando"; }
cuenta_log() { log | grep -cF -- "$1"; }
eventos() { log | grep '^EVENTO' | awk '{print $2}' | tr '\n' ' ' | sed 's/ $//'; }

# ---------------------------------------------------------------------------
# Pruebas
# ---------------------------------------------------------------------------

t_entrada_vacia() { correr_ssh ""; codigo_es 2; sin_docker; }
t_entrada_sin_argumentos() { correr_mano; codigo_es 2; sin_docker; }
t_entrada_nombre_de_rama() { correr_ssh "main"; codigo_es 2; sin_docker; }
t_entrada_inyeccion() {
  correr_ssh "; rm -rf /"; codigo_es 2
  correr_ssh "\$(touch $T/pwn)"; codigo_es 2
  correr_ssh "$SHA_FALSO; touch $T/pwn"; codigo_es 2
  [[ ! -e "$T/pwn" ]] || fallar "se ejecutó la entrada"
  sin_docker
}
t_entrada_con_salto_de_linea() {
  correr_ssh "$SHA_FALSO"$'\n'"; touch $T/pwn"; codigo_es 2
  correr_ssh "$SHA_FALSO"$'\n'; codigo_es 2
  [[ ! -e "$T/pwn" ]] || fallar "se ejecutó la entrada"
  sin_docker
}
t_entrada_39_caracteres() { correr_ssh "${SHA_FALSO:1}"; codigo_es 2; sin_docker; }
t_entrada_41_caracteres() { correr_ssh "${SHA_FALSO}a"; codigo_es 2; sin_docker; }
t_entrada_mayusculas() { correr_ssh "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"; codigo_es 2; sin_docker; }
t_entrada_ssh_vacia_ignora_argumento() {
  # Con SSH_ORIGINAL_COMMAND definido (aunque vacío) manda ese valor, no $1.
  SALIDA="$(cd "$T" && env SSH_ORIGINAL_COMMAND="" PATH="$T/bin:$PATH" FAKE_DIR="$T/fake" \
    bash "$T/proyecto/deploy/desplegar.sh" "$INICIAL" 2>&1)"; CODIGO=$?
  codigo_es 2; sin_docker
}

t_commit_desconocido() {
  correr_mano "$SHA_FALSO"; codigo_es 1; sin_docker; head_es "$INICIAL"
}
t_commit_fuera_de_main() {
  # Un commit que existe localmente pero solo en una rama lateral.
  (
    cd "$T/proyecto" || exit 1
    git checkout -q -b lateral
    echo x > lateral.txt && git add lateral.txt && git commit -q -m lateral
    git checkout -q main
  )
  lateral="$(git -C "$T/proyecto" rev-parse lateral)"
  correr_mano "$lateral"; codigo_es 1
  salida_tiene "no pertenece a main"
  sin_docker; head_es "$INICIAL"
}
t_arbol_sucio() {
  nuevo_commit backend/app.py "print(2)"
  echo "cambio local" >> "$T/proyecto/backend/app.py"
  correr_mano "$NUEVO"; codigo_es 1; salida_tiene "cambios sin confirmar"
  sin_docker; head_es "$INICIAL"
}
t_archivos_sin_seguimiento_no_estorban() {
  nuevo_commit README.md "# nuevo"
  echo "x" > "$T/proyecto/suelto.txt"
  correr_mano "$NUEVO"; codigo_es 0; head_es "$NUEVO"
}
t_rama_equivocada() {
  nuevo_commit backend/app.py "print(2)"
  git -C "$T/proyecto" checkout -q -b otra
  correr_mano "$NUEVO"; codigo_es 1; salida_tiene "rama"
  sin_docker
}
t_ya_desplegado() {
  correr_mano "$INICIAL"; codigo_es 0; salida_tiene "ya está desplegado"
  sin_docker; head_es "$INICIAL"
}
t_commit_mas_antiguo() {
  nuevo_commit backend/app.py "print(2)"; c1="$NUEVO"
  nuevo_commit backend/app.py "print(3)"; c2="$NUEVO"
  git -C "$T/proyecto" pull -q --ff-only origin main
  head_es "$c2"
  correr_mano "$c1"; codigo_es 0; salida_tiene "ya está desplegado"
  sin_docker; head_es "$c2"
}
t_solo_documentacion() {
  nuevo_commit docs/guia.md "guia v2"
  nuevo_commit README.md "# nuevo"
  nuevo_commit .github/workflows/otro.yml "name: x"
  correr_ssh "$NUEVO"; codigo_es 0; salida_tiene "solo de documentación"
  head_es "$NUEVO"; sin_docker
}
t_documentacion_mas_codigo_si_despliega() {
  nuevo_commit docs/guia.md "guia v2"
  nuevo_commit backend/app.py "print(2)"
  correr_ssh "$NUEVO"; codigo_es 0
  log_tiene "EVENTO build"
}
t_orden_correcto() {
  nuevo_commit backend/app.py "print(2)"; nuevo="$NUEVO"
  correr_ssh "$nuevo"; codigo_es 0
  [[ "$(eventos)" == "respaldo tag tag build validar up prune" ]] || fallar "orden de eventos: $(eventos)"
  log_tiene "EVENTO respaldo head=$INICIAL"
  log_tiene "EVENTO build head=$nuevo"
  log_tiene "EVENTO validar head=$nuevo"
  log_tiene "docker tag talentos-api:latest talentos-api:anterior"
  log_tiene "docker tag talentos-web:latest talentos-web:anterior"
  log_tiene "ENV_CADDY_OK"
  sin_marca
  head_es "$nuevo"; salida_tiene "Desplegado: $nuevo"
  log | grep -q 'up -d --wait --wait-timeout' || fallar "up sin --wait y --wait-timeout"
  compgen -G "$T/proyecto/backups/*.sql.gz" >/dev/null || fallar "no hay respaldo"
  if [[ "$(uname -s)" == Linux ]]; then [[ "$(stat -c %a "$T"/proyecto/backups/*.sql.gz)" == "600" ]] || fallar "el respaldo no es 600"; fi
}
t_respaldo_invalido() {
  nuevo_commit backend/app.py "print(2)"
  export FAKE_BACKUP_INVALIDO=1
  correr_ssh "$NUEVO"; codigo_es 1; salida_tiene "respaldo"
  head_es "$INICIAL"; log_no_tiene "EVENTO build"; log_no_tiene "EVENTO up"
}
t_falla_build() {
  nuevo_commit backend/app.py "print(2)"
  export FAKE_BUILD_FALLA=1
  correr_ssh "$NUEVO"; codigo_es 1
  head_es "$INICIAL"
  log_no_tiene "EVENTO up"
  log_tiene "docker tag talentos-api:anterior talentos-api:latest"
  log_tiene "docker tag talentos-web:anterior talentos-web:latest"
  log_no_tiene "EVENTO prune"
  sin_marca
}
t_caddyfile_invalido() {
  nuevo_commit deploy/Caddyfile "caddy roto"
  export FAKE_CADDY_INVALIDO=1
  correr_ssh "$NUEVO"; codigo_es 1; salida_tiene "Caddyfile"
  head_es "$INICIAL"
  log_no_tiene "EVENTO up"
  log_tiene "docker tag talentos-web:anterior talentos-web:latest"
  sin_marca
}
t_falla_up_sin_migracion_revierte() {
  nuevo_commit backend/app.py "print(2)"
  export FAKE_UP_FALLA=1
  correr_ssh "$NUEVO"; codigo_es 1; salida_tiene "revertido"
  head_es "$INICIAL"
  log_tiene "docker tag talentos-api:anterior talentos-api:latest"
  log_tiene "--no-build"
  sin_marca
}
t_salud_falla_sin_migracion_revierte() {
  nuevo_commit backend/app.py "print(2)"
  export FAKE_SALUD=falla
  correr_ssh "$NUEVO"; codigo_es 1; salida_tiene "revertido"
  head_es "$INICIAL"
  log_tiene "docker tag talentos-api:anterior talentos-api:latest"
  log_tiene "--no-build"
  log_no_tiene "EVENTO prune"
  sin_marca
}
t_salud_falla_con_migracion_no_revierte() {
  nuevo_commit backend/app.py "print(2)"
  export FAKE_SALUD=falla FAKE_MIGRA=1
  correr_ssh "$NUEVO"; codigo_es 1
  salida_tiene "NO se revierte"; salida_tiene "backups/talentos-"
  head_es "$NUEVO"
  log_no_tiene "talentos-api:anterior talentos-api:latest"
  log_no_tiene "--no-build"
  log_no_tiene "EVENTO prune"
  con_marca
}
t_reversion_que_tambien_falla() {
  nuevo_commit backend/app.py "print(2)"
  export FAKE_SALUD=siempre
  correr_ssh "$NUEVO"; codigo_es 1; salida_tiene "CRÍTICO"
  con_marca
}
t_caddyfile_cambia_recrea_web() {
  nuevo_commit deploy/Caddyfile "caddy v2"
  correr_ssh "$NUEVO"; codigo_es 0
  log_tiene "--force-recreate"
  log | grep -E -- '--force-recreate.* web$' >/dev/null || fallar "no recrea el servicio web"
}
t_caddyfile_igual_no_recrea_web() {
  nuevo_commit backend/app.py "print(2)"
  correr_ssh "$NUEVO"; codigo_es 0
  log_no_tiene "--force-recreate"
}
t_despliega_el_commit_pedido_aunque_main_avanzo() {
  nuevo_commit backend/app.py "print(2)"; pedido="$NUEVO"
  nuevo_commit backend/app.py "print(3)"; ultimo="$NUEVO"
  correr_ssh "$pedido"; codigo_es 0
  head_es "$pedido"
  [[ "$(head_proyecto)" != "$ultimo" ]] || fallar "desplegó el último commit"
  log_tiene "EVENTO build head=$pedido"
}
t_bloqueo_ocupado() {
  if [[ -e "$T/bin/flock" ]]; then
    if [[ -n "${CI-}" ]]; then echo "  flock no existe y esto es CI" >&2; exit 1; fi
    exit 77
  fi
  nuevo_commit backend/app.py "print(2)"
  candado="$T/proyecto/.git/desplegar.lock"
  ( flock 9 && exec sleep 15 ) 9>"$candado" &
  pid=$!
  sleep 1
  SALIDA="$(cd "$T" && env SSH_ORIGINAL_COMMAND="$NUEVO" PATH="$T/bin:$PATH" FAKE_DIR="$T/fake" \
    DESPLEGAR_ESPERA=0 DESPLEGAR_ESPERA_LOCK=1 bash "$T/proyecto/deploy/desplegar.sh" 2>&1)"; CODIGO=$?
  kill "$pid" 2>/dev/null
  codigo_es 1; salida_tiene "otro despliegue"
  sin_docker; head_es "$INICIAL"
}
t_sin_valores_del_env_en_la_salida() {
  nuevo_commit backend/app.py "print(2)"
  correr_ssh "$NUEVO"; codigo_es 0
  for secreto in academia-prueba.test secreto-correo clave-ultra "Juan Perez" usuariodb; do
    [[ "$SALIDA" != *"$secreto"* ]] || fallar "la salida filtra un valor del .env ($secreto)"
  done
  # También en la salida de un fallo.
  nuevo_commit backend/app.py "print(3)"
  export FAKE_BUILD_FALLA=1
  correr_ssh "$NUEVO"; codigo_es 1
  for secreto in academia-prueba.test secreto-correo clave-ultra "Juan Perez" usuariodb; do
    [[ "$SALIDA" != *"$secreto"* ]] || fallar "la salida de un fallo filtra un valor del .env ($secreto)"
  done
}
t_no_borra_respaldos_y_limpia_solo_al_exito() {
  mkdir -p "$T/proyecto/backups"; echo vieja > "$T/proyecto/backups/talentos-antiguo.sql.gz"
  nuevo_commit backend/app.py "print(2)"
  correr_ssh "$NUEVO"; codigo_es 0
  [[ -f "$T/proyecto/backups/talentos-antiguo.sql.gz" ]] || fallar "se borró un respaldo"
  log_tiene "EVENTO prune"
  log_tiene "image prune -f"
}
# --- Despliegue interrumpido -------------------------------------------------

t_interrumpido_tras_merge_y_reintento_con_el_mismo_commit() {
  nuevo_commit backend/app.py "print(2)"
  export FAKE_MATAR_EN=build
  correr_ssh "$NUEVO"
  [[ "$CODIGO" != 0 ]] || fallar "el script debía haber muerto"
  head_es "$NUEVO"; con_marca; log_no_tiene "EVENTO up"
  unset FAKE_MATAR_EN
  correr_ssh "$NUEVO"; codigo_es 0
  salida_tiene "no terminó"; salida_tiene "Desplegado: $NUEVO"
  [[ "$(cuenta_log "EVENTO build")" == 2 ]] || fallar "el reintento no reconstruyó"
  [[ "$(cuenta_log "docker tag talentos-api:latest talentos-api:anterior")" == 1 ]] || fallar ":anterior se sobrescribió con :latest"
  log_tiene "docker tag talentos-api:anterior talentos-api:latest"
  log | grep -E -- '--force-recreate.* web$' >/dev/null || fallar "el reintento no recrea web"
  head_es "$NUEVO"; sin_marca
}
t_interrumpido_sin_atajos_documentacion() {
  # Aunque el commit pedido sea solo de documentación, con marca pendiente se reintenta de verdad.
  nuevo_commit backend/app.py "print(2)"; codigo_antes="$NUEVO"
  nuevo_commit docs/guia.md "guia v2"; solo_docs="$NUEVO"
  export FAKE_MATAR_EN=build
  correr_ssh "$codigo_antes"; con_marca
  unset FAKE_MATAR_EN
  correr_ssh "$solo_docs"; codigo_es 0
  [[ "$(cuenta_log "EVENTO build")" == 2 ]] || fallar "no se reconstruyó"
  head_es "$solo_docs"; sin_marca
}
t_interrumpido_ya_desplegado_no_es_atajo() {
  nuevo_commit backend/app.py "print(2)"
  export FAKE_MATAR_EN=build
  correr_ssh "$NUEVO"; con_marca
  unset FAKE_MATAR_EN
  correr_ssh "$NUEVO"; codigo_es 0
  [[ "$SALIDA" != *"ya está desplegado"* ]] || fallar "usó el atajo de ya desplegado"
  log_tiene "EVENTO up"
}
t_interrumpido_tras_up_con_migracion_reintento_igual() {
  nuevo_commit backend/app.py "print(2)"
  export FAKE_MIGRA=1 FAKE_MATAR_EN=up
  correr_ssh "$NUEVO"; [[ "$CODIGO" != 0 ]] || fallar "debía haber muerto"
  con_marca
  unset FAKE_MATAR_EN
  correr_ssh "$NUEVO"; codigo_es 0
  head_es "$NUEVO"; sin_marca
}
t_interrumpido_tras_up_con_migracion_reintento_con_commit_nuevo() {
  nuevo_commit backend/app.py "print(2)"; primero="$NUEVO"
  export FAKE_MIGRA=1 FAKE_MATAR_EN=up
  correr_ssh "$primero"; con_marca
  unset FAKE_MATAR_EN
  nuevo_commit backend/app.py "print(3)"; segundo="$NUEVO"
  correr_ssh "$segundo"; codigo_es 0
  head_es "$segundo"; log_tiene "EVENTO build head=$segundo"; sin_marca
}
t_reintento_falla_y_la_bd_ya_migro_no_revierte() {
  # La revisión "antes" es la de la marca (rev1); la BD ya está en rev2: no se revierte.
  nuevo_commit backend/app.py "print(2)"
  export FAKE_MIGRA=1 FAKE_MATAR_EN=up
  correr_ssh "$NUEVO"; con_marca
  unset FAKE_MATAR_EN
  export FAKE_SALUD=siempre
  correr_ssh "$NUEVO"; codigo_es 1; salida_tiene "NO se revierte"
  head_es "$NUEVO"; con_marca
}
t_commit_mas_antiguo_que_la_marca_se_rechaza() {
  nuevo_commit backend/app.py "print(2)"; c1="$NUEVO"
  nuevo_commit backend/app.py "print(3)"; c2="$NUEVO"
  printf 'PREVIO=%s\nREVISION=rev1\nSOLICITADO=%s\n' "$c2" "$c2" > "$(GITDIR)/desplegando"
  correr_ssh "$c1"; codigo_es 1; salida_tiene "más antiguo"
  sin_docker; head_es "$INICIAL"; con_marca
}
t_marca_corrupta_se_rechaza() {
  nuevo_commit backend/app.py "print(2)"
  marca="$(GITDIR)/desplegando"
  for contenido in "PREVIO=zzz
REVISION=rev1
SOLICITADO=$INICIAL" "PREVIO=$INICIAL" "" "PREVIO=$INICIAL
REVISION=rev1; touch $T/pwn
SOLICITADO=$INICIAL" "PREVIO=$INICIAL
REVISION=rev1
SOLICITADO=$INICIAL
OTRA=1"; do
    printf '%s\n' "$contenido" > "$marca"
    correr_ssh "$NUEVO"; codigo_es 1; salida_tiene "marca"
    sin_docker; head_es "$INICIAL"; con_marca
  done
  [[ ! -e "$T/pwn" ]] || fallar "se ejecutó el contenido de la marca"
}
t_lector_de_salida_cerrado_no_interrumpe() {
  nuevo_commit backend/app.py "print(2)"
  primera="$(cd "$T" && env SSH_ORIGINAL_COMMAND="$NUEVO" PATH="$T/bin:$PATH" FAKE_DIR="$T/fake" \
    DESPLEGAR_ESPERA=0 DESPLEGAR_INTENTOS=3 bash "$T/proyecto/deploy/desplegar.sh" 2>&1 | head -1; exit "${PIPESTATUS[0]}")"
  CODIGO=$?; SALIDA="$primera"
  codigo_es 0
  head_es "$NUEVO"; sin_marca; log_tiene "EVENTO up"
  registro="$(GITDIR)/desplegar.log"
  [[ -f "$registro" ]] || fallar "no hay registro persistente"
  grep -qF "Desplegado: $NUEVO" "$registro" || fallar "el registro no tiene el mensaje final"
  grep -qF "Respaldo previo:" "$registro" || fallar "el registro está incompleto"
  if [[ "$(uname -s)" == Linux ]]; then [[ "$(stat -c %a "$registro")" == 600 ]] || fallar "el registro no es 600"; fi
}
t_sighup_no_interrumpe() {
  nuevo_commit backend/app.py "print(2)"
  export FAKE_HUP_EN=build
  correr_ssh "$NUEVO"; codigo_es 0
  head_es "$NUEVO"; sin_marca; log_tiene "EVENTO up"
}
t_el_registro_conserva_la_salida() {
  nuevo_commit backend/app.py "print(2)"
  correr_ssh "$NUEVO"; codigo_es 0
  grep -qF "Desplegado: $NUEVO" "$(GITDIR)/desplegar.log" || fallar "falta el mensaje final en el registro"
  correr_mano "$NUEVO"; codigo_es 0
  [[ "$(grep -cF 'Despliegue de' "$(GITDIR)/desplegar.log")" == 2 ]] || fallar "el registro no acumula (tee -a)"
}

t_script_con_lf_y_ejecutable() {
  ! grep -q $'\r' "$RAIZ/deploy/desplegar.sh" || fallar "desplegar.sh tiene CRLF"
  ! grep -q $'\r' "$RAIZ/deploy/tests/desplegar.test.sh" || fallar "las pruebas tienen CRLF"
  head -n 1 "$RAIZ/deploy/desplegar.sh" | grep -q '^#!/usr/bin/env bash$' || fallar "falta el shebang"
  modo="$(git -C "$RAIZ" ls-files -s deploy/desplegar.sh | cut -d' ' -f1)"
  [[ -z "$modo" || "$modo" == 100755 ]] || fallar "desplegar.sh no es ejecutable en git ($modo)"
  grep -q '^main "\$@"' "$RAIZ/deploy/desplegar.sh" || fallar "main no se llama en la última línea"
  [[ "$(tail -n 1 "$RAIZ/deploy/desplegar.sh")" == main\ * ]] || fallar "la última línea no llama a main"
}

# ---------------------------------------------------------------------------
# Ejecución
# ---------------------------------------------------------------------------

if (( $# > 0 )); then
  PRUEBAS=("$@")
else
  mapfile -t PRUEBAS < <(declare -F | awk '{print $3}' | grep '^t_')
fi

total=0; bien=0; mal=0; omitidas=0; lista_omitidas=""
for prueba in "${PRUEBAS[@]}"; do
  total=$((total + 1))
  informe="$( ( setup; "$prueba" ) 2>&1 )"
  codigo=$?
  if (( codigo == 0 )); then
    echo "ok       - $prueba"; bien=$((bien + 1))
  elif (( codigo == 77 )); then
    echo "OMITIDA  - $prueba (no existe flock; en CI esto sería un fallo)"
    omitidas=$((omitidas + 1)); lista_omitidas="$lista_omitidas $prueba"
  else
    echo "FALLO    - $prueba"; printf '%s\n' "$informe"; mal=$((mal + 1))
  fi
done

echo
echo "Total: $total  ok: $bien  fallos: $mal  omitidas: $omitidas${lista_omitidas:+ ($lista_omitidas )}"
(( mal == 0 ))
