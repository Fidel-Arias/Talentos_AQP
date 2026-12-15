#!/bin/sh
# Respaldo de la base de datos de producción (pg_dump comprimido).
# Uso, desde la carpeta del proyecto:  sh deploy/backup.sh
# Cron diario a las 3 a. m. (hora del VPS):
#   0 3 * * * cd /opt/talentos && sh deploy/backup.sh >> /var/log/talentos-backup.log 2>&1
# Copia los respaldos fuera del VPS de vez en cuando y borra los antiguos a mano.
set -eu

DESTINO="${DESTINO:-./backups}"
mkdir -p "$DESTINO"

ARCHIVO="$DESTINO/talentos-$(date +%Y%m%d-%H%M%S).sql.gz"
docker compose -f docker-compose.prod.yml exec -T db \
  sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner' | gzip > "$ARCHIVO"
echo "Respaldo creado: $ARCHIVO"
