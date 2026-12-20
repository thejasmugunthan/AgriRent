#!/bin/bash

set -Eeuo pipefail

echo "======================================"
echo " AgriRent ODBC Lambda Layer Builder"
echo "======================================"

OUTPUT_DIR="/output"
LAYER_DIR="${OUTPUT_DIR}/layer"
RPM_DIR="/tmp/msodbc-rpms"
EXTRACT_DIR="/tmp/msodbc-extracted"

DRIVER_ROOT="${EXTRACT_DIR}/opt/microsoft/msodbcsql18"

# --------------------------------------------------
# 1. Prepare output directories
# --------------------------------------------------

echo "[1/8] Preparing build directories..."

mkdir -p "${OUTPUT_DIR}"

find "${OUTPUT_DIR}" \
    -mindepth 1 \
    -maxdepth 1 \
    -exec rm -rf -- {} +

rm -rf "${RPM_DIR}" "${EXTRACT_DIR}"

mkdir -p "${RPM_DIR}"
mkdir -p "${EXTRACT_DIR}"

mkdir -p "${LAYER_DIR}/lib"
mkdir -p "${LAYER_DIR}/microsoft"

# --------------------------------------------------
# 2. Check runtime environment
# --------------------------------------------------

echo "[2/8] Checking Amazon Linux environment..."

cat /etc/os-release

ARCH=$(uname -m)

if [ "${ARCH}" != "x86_64" ]; then
    echo "ERROR: Expected x86_64 architecture, got ${ARCH}"
    exit 1
fi

# --------------------------------------------------
# 3. Install build dependencies
# --------------------------------------------------

echo "[3/8] Installing build dependencies..."

yum install -y \
    curl \
    ca-certificates \
    findutils \
    file \
    binutils \
    yum-utils \
    cpio \
    unixODBC \
    unixODBC-devel

# --------------------------------------------------
# 4. Import Microsoft signing key
# --------------------------------------------------

echo "[4/7] Checking architecture..."

DRIVER_PATH="${LAYER_DIR}/microsoft/msodbcsql18/lib64/libmsodbcsql-18.4.so.1.1"

python3 - "${DRIVER_PATH}" <<'PY'
import struct
import sys

path = sys.argv[1]

with open(path, "rb") as f:
    header = f.read(20)

if len(header) < 20 or header[:4] != b"\x7fELF":
    raise SystemExit("ERROR: Invalid ELF binary")

if header[4] != 2:
    raise SystemExit("ERROR: Expected 64-bit ELF binary")

if header[5] != 1:
    raise SystemExit("ERROR: Expected little-endian ELF binary")

machine = struct.unpack("<H", header[18:20])[0]

if machine != 62:
    raise SystemExit(
        f"ERROR: Expected x86_64 architecture (62), got {machine}"
    )

print("Architecture verified: Linux x86_64")
PY

# --------------------------------------------------
# 5. Download and verify Microsoft ODBC Driver
# --------------------------------------------------

echo "[5/8] Downloading Microsoft ODBC Driver 18..."

yumdownloader \
    --destdir="${RPM_DIR}" \
    msodbcsql18

RPM_FILE=$(find "${RPM_DIR}" -maxdepth 1 -type f -name "msodbcsql18-*.rpm" | head -n 1)

if [ -z "${RPM_FILE}" ]; then
    echo "ERROR: Microsoft ODBC Driver RPM not downloaded."
    exit 1
fi

echo "Downloaded RPM: ${RPM_FILE}"

echo "Verifying RPM signature..."

rpm --checksig "${RPM_FILE}"

echo "Inspecting RPM dependencies..."

rpm -qpR "${RPM_FILE}"

# --------------------------------------------------
# 6. Extract RPM without installing
# --------------------------------------------------

echo "[6/8] Extracting Microsoft ODBC Driver..."

(
    cd "${EXTRACT_DIR}"

    rpm2cpio "${RPM_FILE}" | cpio -idm --quiet
)

if [ ! -d "${DRIVER_ROOT}" ]; then
    echo "ERROR: Extracted Microsoft ODBC Driver directory not found."
    find "${EXTRACT_DIR}" -maxdepth 5 -type d
    exit 1
fi

DRIVER_PATH=$(find "${DRIVER_ROOT}/lib64" \
    -type f \
    -name "libmsodbcsql-18*.so*" \
    | head -n 1)

if [ -z "${DRIVER_PATH}" ]; then
    echo "ERROR: Microsoft ODBC Driver shared library not found."
    exit 1
fi

echo "Driver found: ${DRIVER_PATH}"

# --------------------------------------------------
# 7. Prepare Lambda layer
# --------------------------------------------------

echo "[7/8] Preparing Lambda layer..."

cp -a "${DRIVER_ROOT}" "${LAYER_DIR}/microsoft/"

# Copy unixODBC libraries

for library in \
    /usr/lib64/libodbc.so* \
    /usr/lib64/libodbcinst.so* \
    /usr/lib64/libodbccr.so* \
    /usr/lib64/libltdl.so*
do
    if [ -e "${library}" ]; then
        cp -a "${library}" "${LAYER_DIR}/lib/"
    fi
done

# Check required unixODBC library

if [ ! -f "${LAYER_DIR}/lib/libodbc.so.2" ]; then
    echo "ERROR: libodbc.so.2 was not copied."
    exit 1
fi

# Configure Microsoft ODBC Driver

DRIVER_FILENAME=$(basename "${DRIVER_PATH}")

cat > "${LAYER_DIR}/odbcinst.ini" <<EOF
[ODBC Driver 18 for SQL Server]
Description=Microsoft ODBC Driver 18 for SQL Server
Driver=/opt/microsoft/msodbcsql18/lib64/${DRIVER_FILENAME}
UsageCount=1
EOF

# --------------------------------------------------
# 8. Build summary
# --------------------------------------------------

echo "[8/8] Build summary..."

echo ""
echo "Layer structure:"
find "${LAYER_DIR}" -maxdepth 4 -type f

echo ""
echo "Driver:"
echo "${DRIVER_FILENAME}"

echo ""
echo "Layer size:"
du -sh "${LAYER_DIR}"

echo ""
echo "ODBC layer preparation completed successfully."
