#!/bin/bash

set -Eeuo pipefail

echo "======================================"
echo " AgriRent ODBC Layer Validation"
echo "======================================"

LAYER_DIR="/output/layer"

# --------------------------------------------------
# 1. Check layer directory
# --------------------------------------------------

echo "[1/7] Checking layer directory..."

if [ ! -d "${LAYER_DIR}" ]; then
    echo "ERROR: Layer directory does not exist."
    exit 1
fi

# --------------------------------------------------
# 2. Check unixODBC
# --------------------------------------------------

echo "[2/7] Checking unixODBC..."

ODBC_LIBRARY="${LAYER_DIR}/lib/libodbc.so.2"

if [ ! -f "${ODBC_LIBRARY}" ]; then
    echo "ERROR: libodbc.so.2 missing."
    exit 1
fi

if [ ! -f "${LAYER_DIR}/lib/libodbcinst.so.2" ]; then
    echo "ERROR: libodbcinst.so.2 missing."
    exit 1
fi

echo "unixODBC libraries found."

# --------------------------------------------------
# 3. Check Microsoft ODBC Driver
# --------------------------------------------------

echo "[3/7] Checking Microsoft ODBC Driver..."

DRIVER_FILE=$(find \
    "${LAYER_DIR}/microsoft/msodbcsql18/lib64" \
    -type f \
    -name "libmsodbcsql-18*.so*" \
    | head -n 1)

if [ -z "${DRIVER_FILE}" ]; then
    echo "ERROR: Microsoft ODBC Driver 18 missing."
    exit 1
fi

echo "Driver: ${DRIVER_FILE}"

# --------------------------------------------------
# 4. Check architecture
# --------------------------------------------------

echo "[4/7] Checking architecture..."

file "${ODBC_LIBRARY}"
file "${DRIVER_FILE}"

if ! file "${DRIVER_FILE}" | grep -q "x86-64"; then
    echo "ERROR: Driver is not x86-64."
    exit 1
fi

# --------------------------------------------------
# 5. Check ODBC configuration
# --------------------------------------------------

echo "[5/7] Checking ODBC configuration..."

ODBC_CONFIG="${LAYER_DIR}/odbcinst.ini"

if [ ! -f "${ODBC_CONFIG}" ]; then
    echo "ERROR: odbcinst.ini missing."
    exit 1
fi

if ! grep -q "ODBC Driver 18 for SQL Server" "${ODBC_CONFIG}"; then
    echo "ERROR: ODBC Driver 18 configuration missing."
    exit 1
fi

if ! grep -q "/opt/microsoft/msodbcsql18/lib64/" "${ODBC_CONFIG}"; then
    echo "ERROR: Incorrect driver path in odbcinst.ini."
    exit 1
fi

cat "${ODBC_CONFIG}"

# --------------------------------------------------
# 6. Check shared-library dependencies
# --------------------------------------------------

echo "[6/7] Checking shared-library dependencies..."

export LD_LIBRARY_PATH="${LAYER_DIR}/lib:${LAYER_DIR}/microsoft/msodbcsql18/lib64:${LD_LIBRARY_PATH:-}"

echo ""
echo "Microsoft ODBC Driver dependencies:"

ldd "${DRIVER_FILE}" | tee /output/driver-dependencies.txt

if grep -q "not found" /output/driver-dependencies.txt; then
    echo "ERROR: Microsoft ODBC Driver has missing dependencies."
    exit 1
fi

echo ""
echo "unixODBC dependencies:"

ldd "${ODBC_LIBRARY}" | tee /output/unixodbc-dependencies.txt

if grep -q "not found" /output/unixodbc-dependencies.txt; then
    echo "ERROR: unixODBC has missing dependencies."
    exit 1
fi

# --------------------------------------------------
# 7. Final checks
# --------------------------------------------------

echo "[7/7] Final validation..."

echo ""
echo "Layer structure:"
find "${LAYER_DIR}" -maxdepth 4 -type f

echo ""
echo "Layer size:"
du -sh "${LAYER_DIR}"

echo ""
echo "======================================"
echo " ODBC Layer Validation Passed"
echo "======================================"
