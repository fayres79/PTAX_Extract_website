#!/bin/bash
cd "$(dirname "$0")"
/usr/bin/open "http://127.0.0.1:8765/"
exec python3 ptax_local_server.py
