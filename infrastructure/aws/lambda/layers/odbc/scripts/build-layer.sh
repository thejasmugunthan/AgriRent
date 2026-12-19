#!/bin/bash

set -Eeuo pipefail

echo "======================================"
echo " AgriRent ODBC Lambda Layer Builder"
echo "======================================"

OUTPUT_DIR="/output"
LAYER_DIR="${OUTPUT_DIR}/layer"

DRIVER_ROOT="/opt/microsoft/msodbcsql18"

mkdir -p "${OUTPUT_DIR}"

find "${OUTPUT_DIR}" \
    -mindepth 1 \
    -maxdepth 1 \
    -exec rm -rf -- {} +

mkdir -p "${LAYER_DIR}/lib"
mkdir -p "${LAYER_DIR}/microsoft"

echo "[1/7] Checking Amazon Linux version..."

cat /etc/os-release

echo "[2/7] Installing build dependencies..."

yum install -y \
    curl \
    ca-certificates \
    findutils \
    file \
    binutils \
    yum-utils \
    unixODBC \
    unixODBC-devel

echo "[3/7] Configuring Microsoft repository..."

curl -fsSL \
    https://packages.microsoft.com/config/rhel/7/prod.repo \
    -o /etc/yum.repos.d/mssql-release.repo

echo "[4/7] Checking OpenSSL packages..."

rpm -qa | grep -E 'openssl.*libs' || true

echo "[5/7] Downloading and installing Microsoft ODBC Driver 18..."

# Preserve Amazon Linux 2's openssl-snapsafe-libs (same ABI as Lambda runtime)
# instead of letting yum pull conflicting openssl-libs.
rm -f /tmp/msodbcsql18-*.rpm
yumdownloader --destdir=/tmp msodbcsql18
ACCEPT_EULA=Y rpm -ivh --nodeps /tmp/msodbcsql18-*.rpm
rm -f /tmp/msodbcsql18-*.rpm

echo "[6/7] Locating driver..."

DRIVER_PATH=$(find "${DRIVER_ROOT}" \
    -name "libmsodbcsql-18*.so*" \
    -type f | head -n 1)

if [ -z "${DRIVER_PATH}" ]; then
    echo "ERROR: ODBC driver not found."
    exit 1
fi

echo "Driver: ${DRIVER_PATH}"

echo "[7/7] Preparing layer..."

cp -a "${DRIVER_ROOT}" "${LAYER_DIR}/microsoft/"

for library in \
    /usr/lib64/libodbc.so* \
    /usr/lib64/libodbcinst.so* \
    /usr/lib64/libodbccr.so*
do
    if [ -e "${library}" ]; then
        cp -a "${library}" "${LAYER_DIR}/lib/"
    fi
done

DRIVER_FILENAME=$(basename "${DRIVER_PATH}")

cat > "${LAYER_DIR}/odbcinst.ini" <<EOF
[ODBC Driver 18 for SQL Server]
Description=Microsoft ODBC Driver 18 for SQL Server
Driver=/opt/microsoft/msodbcsql18/lib64/${DRIVER_FILENAME}
UsageCount=1
EOF

echo "ODBC layer preparation completed."
