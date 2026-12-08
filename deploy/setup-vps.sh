#!/usr/bin/env bash
# Persiapan VPS Ubuntu 22.04/24.04 untuk Karyawan AI. Jalankan sebagai root:  sudo bash deploy/setup-vps.sh
# Aman diulang. TIDAK mematikan login password SSH otomatis (agar Anda tidak terkunci); lihat pesan akhir.
set -euo pipefail

[ "$(id -u)" -eq 0 ] || { echo "Jalankan sebagai root: sudo bash $0"; exit 1; }
. /etc/os-release
case "${ID}" in ubuntu|debian) ;; *) echo "Skrip ini untuk Ubuntu/Debian (terdeteksi: ${ID})"; exit 1;; esac

APP_USER="${APP_USER:-deploy}"

echo "==> Update paket & alat dasar"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y && apt-get upgrade -y
apt-get install -y ca-certificates curl gnupg ufw fail2ban unattended-upgrades sqlite3 cron

echo "==> Zona waktu Asia/Jakarta"
timedatectl set-timezone Asia/Jakarta || true

echo "==> Swap 2GB (jika RAM <= 2GB dan belum ada swap)"
MEM_MB=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
if [ "$MEM_MB" -le 2100 ] && [ -z "$(swapon --show --noheadings)" ]; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "==> Docker (repo resmi)"
if ! command -v docker >/dev/null; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL "https://download.docker.com/linux/${ID}/gpg" -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/${ID} ${VERSION_CODENAME} stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -y
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
fi
systemctl enable --now docker

echo "==> User non-root '${APP_USER}'"
if ! id "${APP_USER}" >/dev/null 2>&1; then
  adduser --disabled-password --gecos "" "${APP_USER}"
  if [ -f /root/.ssh/authorized_keys ]; then
    install -d -m 700 -o "${APP_USER}" -g "${APP_USER}" "/home/${APP_USER}/.ssh"
    install -m 600 -o "${APP_USER}" -g "${APP_USER}" /root/.ssh/authorized_keys "/home/${APP_USER}/.ssh/authorized_keys"
  fi
fi
usermod -aG docker "${APP_USER}"

echo "==> Firewall (SSH, 80, 443 saja)"
ufw default deny incoming && ufw default allow outgoing
ufw allow OpenSSH && ufw allow 80/tcp && ufw allow 443/tcp
ufw --force enable

echo "==> fail2ban & update keamanan otomatis"
systemctl enable --now fail2ban
dpkg-reconfigure -f noninteractive unattended-upgrades || true

echo "==> Rotasi log Docker"
cat > /etc/docker/daemon.json <<'EOF'
{ "log-driver": "json-file", "log-opts": { "max-size": "10m", "max-file": "3" } }
EOF
systemctl restart docker

cat <<EOF

SELESAI. Langkah berikutnya (penting):
 1. Dari komputer Anda, pastikan bisa login:  ssh ${APP_USER}@IP_VPS   (memakai SSH key)
 2. Setelah berhasil, matikan login password & root di /etc/ssh/sshd_config:
      PasswordAuthentication no
      PermitRootLogin no
    lalu: systemctl restart ssh
 3. Lanjut ke docs/VPS.md bagian "Deploy aplikasi".
Catatan: Docker mengabaikan aturan ufw untuk port yang di-publish. Karena compose ini hanya
mem-publish 80/443 (dan 8800 ke 127.0.0.1), konfigurasinya aman; jangan menambah 'ports:' publik tanpa berpikir.
EOF
