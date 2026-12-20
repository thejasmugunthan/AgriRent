#!/bin/bash

set -Eeuo pipefail

echo "======================================"
echo " AgriRent ODBC Layer Validation"
echo "======================================"

LAYER_DIR="/output/layer"
DEPENDENCY_DIR="/output"

# --------------------------------------------------
# 1. Check layer directory
# --------------------------------------------------

echo "[1/7] Checking layer directory..."

if [ ! -d "${LAYER_DIR}" ]; then
    echo "ERROR: Layer directory does not exist: ${LAYER_DIR}"
    exit 1
fi

if [ ! -d "${LAYER_DIR}/lib" ]; then
    echo "ERROR: Layer lib directory missing."
    exit 1
fi

if [ ! -d "${LAYER_DIR}/microsoft/msodbcsql18/lib64" ]; then
    echo "ERROR: Microsoft ODBC directory missing."
    exit 1
fi

echo "Layer directory found."

# --------------------------------------------------
# 2. Check unixODBC libraries
# --------------------------------------------------

echo "[2/7] Checking unixODBC..."

ODBC_LIBRARY="${LAYER_DIR}/lib/libodbc.so.2"
ODBCINST_LIBRARY="${LAYER_DIR}/lib/libodbcinst.so.2"

if [ ! -e "${ODBC_LIBRARY}" ]; then
    echo "ERROR: libodbc.so.2 missing."
    exit 1
fi

if [ ! -e "${ODBCINST_LIBRARY}" ]; then
    echo "ERROR: libodbcinst.so.2 missing."
    exit 1
fi

echo "unixODBC libraries found."

# --------------------------------------------------
# 3. Check Microsoft ODBC Driver (dynamic discovery)
# --------------------------------------------------

echo "[3/7] Checking Microsoft ODBC Driver..."

DRIVER_FILE=$(find \
    "${LAYER_DIR}/microsoft/msodbcsql18/lib64" \
    -maxdepth 1 \
    -type f \
    -name "libmsodbcsql-*.so*" \
    -print -quit)

if [ -z "${DRIVER_FILE}" ]; then
    echo "ERROR: Microsoft ODBC Driver 18 missing."
    find "${LAYER_DIR}/microsoft" -maxdepth 5 -print
    exit 1
fi

echo "Driver found: ${DRIVER_FILE}"

# --------------------------------------------------
# 4. Check ELF architecture via Python (no file cmd)
# --------------------------------------------------

echo "[4/7] Checking architecture..."

python3 - "${ODBC_LIBRARY}" "${ODBCINST_LIBRARY}" "${DRIVER_FILE}" <<'PY'
import struct
import sys

def validate_elf(path):
    with open(path, "rb") as f:
        header = f.read(20)

    if len(header) < 20:
        raise SystemExit(f"ERROR: Invalid ELF file: {path}")

    if header[:4] != b"\x7fELF":
        raise SystemExit(f"ERROR: Not an ELF binary: {path}")

    if header[4] != 2:
        raise SystemExit(f"ERROR: Expected 64-bit ELF: {path}")

    if header[5] != 1:
        raise SystemExit(f"ERROR: Expected little-endian ELF: {path}")

    machine = struct.unpack("<H", header[18:20])[0]

    if machine != 62:
        raise SystemExit(
            f"ERROR: Expected x86_64 architecture (62), got {machine}: {path}"
        )

    print(f"Architecture verified: x86_64 - {path}")

for binary in sys.argv[1:]:
    validate_elf(binary)
PY

# --------------------------------------------------
# 5. Check ODBC configuration
# --------------------------------------------------

echo "[5/7] Checking ODBC configuration..."

ODBC_CONFIG="${LAYER_DIR}/odbcinst.ini"

if [ ! -f "${ODBC_CONFIG}" ]; then
    echo "ERROR: odbcinst.ini missing."
    exit 1
fi

if ! grep -Fq "[ODBC Driver 18 for SQL Server]" "${ODBC_CONFIG}"; then
    echo "ERROR: ODBC Driver 18 configuration missing."
    exit 1
fi

EXPECTED_DRIVER_PATH="/opt/microsoft/msodbcsql18/lib64/$(basename "${DRIVER_FILE}")"

if ! grep -Fq "Driver=${EXPECTED_DRIVER_PATH}" "${ODBC_CONFIG}"; then
    echo "ERROR: Incorrect driver path in odbcinst.ini."
    echo "Expected: ${EXPECTED_DRIVER_PATH}"
    exit 1
fi

echo "ODBC configuration verified."
cat "${ODBC_CONFIG}"

# --------------------------------------------------
# 6. Check shared-library dependencies
# --------------------------------------------------

echo "[6/7] Checking shared-library dependencies..."

export LD_LIBRARY_PATH="${LAYER_DIR}/lib:${LAYER_DIR}/microsoft/msodbcsql18/lib64:${LD_LIBRARY_PATH:-}"

echo ""
echo "Microsoft ODBC Driver dependencies:"

if ! ldd "${DRIVER_FILE}" | tee "${DEPENDENCY_DIR}/driver-dependencies.txt"; then
    echo "ERROR: Unable to inspect Microsoft ODBC Driver dependencies."
    exit 1
fi

if grep -q "not found" "${DEPENDENCY_DIR}/driver-dependencies.txt"; then
    echo "ERROR: Microsoft ODBC Driver has missing dependencies."
    exit 1
fi

echo ""
echo "unixODBC dependencies:"

if ! ldd "${ODBC_LIBRARY}" | tee "${DEPENDENCY_DIR}/unixodbc-dependencies.txt"; then
    echo "ERROR: Unable to inspect unixODBC dependencies."
    exit 1
fi

if grep -q "not found" "${DEPENDENCY_DIR}/unixodbc-dependencies.txt"; then
    echo "ERROR: unixODBC has missing dependencies."
    exit 1
fi

echo "No unresolved shared-library dependencies detected."

# --------------------------------------------------
# 7. Final checks
# --------------------------------------------------

echo "[7/7] Final validation..."

if [ ! -f "${LAYER_DIR}/odbcinst.ini" ]; then
    echo "ERROR: ODBC configuration file missing."
    exit 1
fi

if [ ! -f "${LAYER_DIR}/microsoft/msodbcsql18/ACCEPT_EULA" ]; then
    echo "WARNING: Microsoft ODBC EULA acceptance file missing."
fi

echo ""
echo "Layer structure:"
find "${LAYER_DIR}" -maxdepth 5 \( -type f -o -type l \) | sort

echo ""
echo "Layer size:"
du -sh "${LAYER_DIR}"

echo ""
echo "Dependency reports:"
echo "${DEPENDENCY_DIR}/driver-dependencies.txt"
echo "${DEPENDENCY_DIR}/unixodbc-dependencies.txt"

echo ""
echo "======================================"
echo " ODBC Layer Validation Passed"
echo "======================================"
