#!/bin/sh
set -eu
cd /app
exec python -m mateat.bootstrap python app.py
