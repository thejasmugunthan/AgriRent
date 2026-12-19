#!/bin/bash

set -Eeuo pipefail

echo "======================================"
echo " AgriRent ODBC Lambda Layer Builder"
echo "======================================"

OUTPUT_DIR="/output"
LAYER_DIR="${OUTPUT_DIR}/layer"

DRIVER_NAME="ODBC Driver 18 for SQL Server"
DRIVER_ROOT="/opt/microsoft/msodbcsql18"

echo "[1/8] Preparing output directory..."

# Do not delete the mounted /output directory.
mkdir -p "${OUTPUT_DIR}"
find "${OUTPUT_DIR}" -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +

mkdir -p "${LAYER_DIR}/lib"
mkdir -p "${LAYER_DIR}/microsoft"
mkdir -p "${LAYER_DIR}/bin"

echo "[2/8] Checking build environment..."

if ! command -v yum >/dev/null 2>&1; then
    echo "ERROR: yum is unavailable."
    exit 1
fi

echo "[3/8] Installing required packages..."

yum install -y \
    curl \
    ca-certificates \
    findutils \
    file \
    binutils \
    unixODBC \
    unixODBC-devel

echo "[4/8] Configuring Microsoft repository..."

curl -fsSL \
    https://packages.microsoft.com/config/rhel/7/prod.repo \
    -o /etc/yum.repos.d/mssql-release.repo

echo "[5/8] Installing Microsoft ODBC Driver 18..."

ACCEPT_EULA=Y yum install -y msodbcsql18

if [ ! -d "${DRIVER_ROOT}" ]; then
    echo "ERROR: Microsoft ODBC Driver installation failed."
    exit 1
fi

echo "[6/8] Locating Microsoft driver..."

DRIVER_PATH=$(find "${DRIVER_ROOT}" \
    -type f \
    -name "libmsodbcsql-18*.so*" \
    | head -n 1)

if [ -z "${DRIVER_PATH}" ]; then
    echo "ERROR: Microsoft ODBC driver library not found."
    exit 1
fi

echo "Driver found: ${DRIVER_PATH}"

echo "[7/8] Copying driver and unixODBC libraries..."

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

echo "[8/8] Creating ODBC configuration..."

ACTUAL_DRIVER_NAME=$(basename "${DRIVER_PATH}")

cat > "${LAYER_DIR}/odbcinst.ini" <<EOF
[${DRIVER_NAME}]
Description=Microsoft ODBC Driver 18 for SQL Server
Driver=/opt/microsoft/msodbcsql18/lib64/${ACTUAL_DRIVER_NAME}
UsageCount=1
EOF

echo "======================================"
echo " Initial ODBC layer build completed"
echo "======================================"

find "${LAYER_DIR}" -maxdepth 3 -type f
