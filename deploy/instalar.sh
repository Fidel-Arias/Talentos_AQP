#!/bin/sh
# Instalación inicial en el VPS (Ubuntu/Debian), como root, desde la carpeta del proyecto:
#   cd /opt/talentos && sh deploy/instalar.sh
# Instala Docker si falta, abre el firewall, crea .env con secretos aleatorios
# (si aún no existe), revisa el DNS y levanta docker-compose.prod.yml.
# Se puede volver a ejecutar sin problema: no toca un .env que ya existe.
set -eu

cd "$(dirname "$0")/.."
COMPOSE="docker compose -f docker-compose.prod.yml"

echo "==> Docker"
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sh
fi
docker compose version

echo "==> Firewall"
if command -v ufw >/dev/null 2>&1; then
  ufw allow OpenSSH >/dev/null
  ufw allow 80/tcp >/dev/null
  ufw allow 443/tcp >/dev/null
  ufw allow 443/udp >/dev/null
  ufw --force enable >/dev/null
  ufw status | head -n 12
else
  echo "ufw no está instalado: asegúrate de que los puertos 80 y 443 estén abiertos."
fi

echo "==> Configuración (.env)"
if [ ! -f .env ]; then
  cp docker.env.example .env
  PG_PASS="$(openssl rand -hex 24)"
  JWT="$(openssl rand -base64 64 | tr -dc 'A-Za-z0-9' | cut -c1-64)"
  printf "Correo para Let's Encrypt (avisos del certificado): "
  read -r CORREO
  sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=${PG_PASS}|" .env
  sed -i "s|^JWT_SECRET=.*|JWT_SECRET=${JWT}|" .env
  sed -i "s|^ACME_EMAIL=.*|ACME_EMAIL=${CORREO}|" .env
  chmod 600 .env
  echo ".env creado con contraseña de BD y JWT_SECRET aleatorios."
  echo "Las credenciales de Mercado Pago (MP_*) se completan después en .env."
else
  echo ".env ya existe: no se modifica."
fi

DOMINIO="$(grep '^DOMINIO=' .env | cut -d= -f2)"

echo "==> DNS de ${DOMINIO}"
IP_VPS="$(curl -fsS -4 https://api.ipify.org || echo desconocida)"
for HOST in "$DOMINIO" "www.$DOMINIO"; do
  IP_DNS="$(getent ahostsv4 "$HOST" | awk 'NR==1{print $1}')"
  if [ "$IP_DNS" = "$IP_VPS" ]; then
    echo "OK  $HOST -> $IP_DNS"
  else
    echo "OJO $HOST -> ${IP_DNS:-sin registro} (la IP de este VPS es $IP_VPS)"
    echo "    Crea un registro A de $HOST hacia $IP_VPS; el HTTPS no saldrá hasta que apunte aquí."
  fi
done

echo "==> Levantando los contenedores (la primera vez tarda unos minutos)"
$COMPOSE up -d --build --wait
$COMPOSE ps

echo "==> Periodo de inscripciones"
# Sin periodo, /api/v1/inscripciones/oferta responde 404 y la web no muestra horarios.
# Es idempotente: si el periodo ya existe, no lo modifica.
$COMPOSE exec -T api python -m app.modules.inscripciones.cargar_periodo

echo
echo "Listo. Revisa el certificado con:  $COMPOSE logs -f web"
echo "Crea el primer admin con:"
echo "  $COMPOSE exec api python -m app.modules.auth.crear_admin --correo TU_CORREO"
