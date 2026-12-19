#!/bin/bash

set -Eeuo pipefail

echo "======================================"
echo " AgriRent ODBC Layer Validation"
echo "======================================"

LAYER_DIR="/output/layer"

# Check directory
if [ ! -d "${LAYER_DIR}" ]; then
    echo "ERROR: Layer directory does not exist."
    exit 1
fi

echo "[1/6] Checking unixODBC..."

if [ ! -f "${LAYER_DIR}/lib/libodbc.so.2" ]; then
    echo "ERROR: libodbc.so.2 missing."
    exit 1
fi

echo "unixODBC found."

echo "[2/6] Checking Microsoft driver..."

DRIVER_FILE=$(find \
    "${LAYER_DIR}/microsoft/msodbcsql18/lib64" \
    -type f \
    -name "libmsodbcsql-18*.so*" \
    | head -n 1)

if [ -z "${DRIVER_FILE}" ]; then
    echo "ERROR: Microsoft ODBC Driver 18 missing."
    exit 1
fi

echo "Microsoft driver found: ${DRIVER_FILE}"

echo "[3/6] Checking driver configuration..."

if [ ! -f "${LAYER_DIR}/odbcinst.ini" ]; then
    echo "ERROR: odbcinst.ini missing."
    exit 1
fi

cat "${LAYER_DIR}/odbcinst.ini"

echo "[4/6] Checking library architecture..."

file "${DRIVER_FILE}"

echo "[5/6] Checking shared-library dependencies..."

ldd "${DRIVER_FILE}" | tee /output/driver-dependencies.txt

if grep -q "not found" /output/driver-dependencies.txt; then
    echo "ERROR: Missing shared-library dependencies."
    exit 1
fi

echo "[6/6] Checking unixODBC dependencies..."

ldd "${LAYER_DIR}/lib/libodbc.so.2"

if ldd "${LAYER_DIR}/lib/libodbc.so.2" | grep -q "not found"; then
    echo "ERROR: unixODBC dependencies missing."
    exit 1
fi

echo "======================================"
echo " Initial validation passed"
echo "======================================"