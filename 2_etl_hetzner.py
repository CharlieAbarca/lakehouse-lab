import argparse 
import json
import shutil
import sys
import duckdb # base de datos
import pyarrow as pa
from deltalake import DeltaTable, write_deltalake
from datetime importe datetime, timezone
from pathlib import Path

RAIZ = PATH(__file__).resolve().parent # PATH convierte a objeto de rutas, resolve consigue la ruta exacta, parent carpeta
R2 = RAIZ / 'r2_bucket'
BRONZE = R2 / 'bronze'
SILVER = R2 / 'silver'
GOLD = R2 / 'gold'
QUARANTINE = R2 / 'quarantine'

# este es el esquema OFICIAL, lo que debemos seguir siempre
ESQUEMA_OBLIGATORIO = {
    'clientes.csv' : ['cliente_id', 'nombre', 'correo', 'ciudad'],
    'ventas.csv' : ['venta_id', 'cliente_id', 'producto', 'monto', 'fecha']
}
