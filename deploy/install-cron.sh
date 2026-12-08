#!/usr/bin/env bash
# Pasang backup harian (02:30 WIB) + pembersihan. Jalankan dari folder proyek, sebagai user deploy:  bash deploy/install-cron.sh
set -euo pipefail
DIR="$(cd "$(dirname "$0")/.." && pwd)"
LINE="30 2 * * * cd ${DIR} && docker compose exec -T app python tools/backup.py --out /app/backups --keep 14 >> ${DIR}/backups/backup.log 2>&1"
mkdir -p "${DIR}/backups"
( crontab -l 2>/dev/null | grep -v 'tools/backup.py' ; echo "${LINE}" ) | crontab -
echo "Cron terpasang:"; crontab -l | grep backup.py
echo "Uji sekarang:  docker compose exec -T app python tools/backup.py --out /app/backups"
echo "Penting: salin folder backups/ ke luar VPS secara berkala (mis. rclone/scp ke penyimpanan lain)."
