# AWS Lambda ODBC Layer (`msodbcsql18`)

Packaging workspace for the AWS Lambda layer providing **Microsoft ODBC Driver 18 for SQL Server** (`msodbcsql18`) and **unixODBC** for `pyodbc` on Python 3.11 / Amazon Linux.

## Structure
- `scripts/` — Layer build and packaging scripts.
- `config/` — ODBC configuration files (`odbcinst.ini`, `odbc.ini`).
- `README.md` — Layer setup and attachment instructions.

## Target Function
- Lambda function: `agrirent-backend`
- Region: `ap-south-1`
- Database: AWS RDS SQL Server (`AgriRentDB`)
