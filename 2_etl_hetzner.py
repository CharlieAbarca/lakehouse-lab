import argparse 
import json
import shutil
import sys
import duckdb # base de datos
import pyarrow as pa
from deltalake import DeltaTable, write_deltalake
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent # PATH convierte a objeto de rutas, resolve consigue la ruta exacta, parent carpeta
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

# Funcionalidad: Extraer el nombre de las columnas de los csv
def columnas_de_csv(con, ruta):
    ruta_sql = ruta.as_posix().replace("'","''") 
    filas = con.execute(
        f"DESCRIBE SELECT * FROM read_csv('{ruta_sql}', header=true, all_varchar=true)"
    ).fetchall()
    return [fila[0] for fila in filas]

# Funcionalidad: Validar el esquema, es decir, columnas
def validar_esquema(con):
    problemas = []
    for nombre, requeridas in ESQUEMA_OBLIGATORIO.items():
        ruta = BRONZE / nombre
        if not ruta.exists():
            problemas.append({
                'archivo': nombre,
                'error' : 'archivo_no_existe',
                'columnas_faltantes' : requeridas,
                'columnas_encontradas': [],
            })
            continue

        encontradas = [c.strip().lower() for c in columnas_de_csv(con,ruta)]
        faltantes = [c for c in requeridas if c not in encontradas]
        if faltantes:
            problemas.append({
                'archivo': nombre,
                'error' : 'columnas_faltantes',
                'columnas_faltantes' : faltantes,
                'columnas_encontradas' : encontradas
            })
    return problemas

def a_arrow(relacion): # relación: es una consulta, que vamos a convertir apache arrow
    # .arrow() devuelve una Table en unas versiones y un RecordBatchReader en otras
    resultado = relacion.arrow()
    if hasattr(resultado, 'read_all'):
        return resultado.read_all()
    else:
        return resultado

def capitalizar(columna):
    return f'upper(left(trim({columna}), 1)) || lower(substr(trim({columna}), 2))'

def cuarentena_alerta(problemas):
    QUARANTINE.mkdir(parents=True, exist_ok=True)
    sello = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    for p in problemas:
        origen = BRONZE / p['archivo']
        if origen.exists():
            destino = QUARANTINE / f"{sello}_{p['archivo']}"
            shutil.copy2(origen, destino)
            p['copiado_a'] = destino.relative_to(RAIZ).as_posix()

    payload= {
        'severidad': 'CRITICAL',
        'servicio' : 'etl_hetzner',
        'evento' : 'schema_mismatch',
        'timestamp_utc' : sello,
        'detalle': problemas,
        'accion': 'Pipeline detenido. Silver y Gold NO fueron modificados.',
    }
    print('\n=== ALERTA (simulación Telegram/Slack) ===')
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    sys.exit(1)

def limpiar_clientes(con):
    ruta = (BRONZE / 'clientes.csv').as_posix().replace("'","''")
    sql = f'''
        WITH limpio AS (
            SELECT
                TRY_CAST(trim(cliente_id) AS BIGINT) AS cliente_id,
                {capitalizar('nombre')}              AS nombre,
                lower(trim(correo))                  AS correo,
                {capitalizar('ciudad')}              AS ciudad
            FROM read_csv('{ruta}', header=true, all_varchar=true)
            WHERE upper(trim(cliente_id)) <> 'TOTAL GENERAL'
        )
        SELECT * FROM limpio
        WHERE cliente_id IS NOT NULL
        QUALIFY ROW_NUMBER() OVER(PARTITION BY cliente_id ORDER BY correo DESC) = 1
        ORDER BY cliente_id
    '''
    return a_arrow(con.sql(sql))

def limpiar_ventas(con):
    ruta = (BRONZE / 'ventas.csv').as_posix().replace("'","''")
    sql = f'''
        WITH limpio AS (
            SELECT
                TRY_CAST(trim(venta_id) AS BIGINT) AS venta_id,
                TRY_CAST(trim(cliente_id) AS BIGINT) AS cliente_id,
                {capitalizar('producto')}   AS producto,
                TRY_CAST(trim(monto) AS DOUBLE) AS monto,
                TRY_CAST(trim(fecha) AS DATE)   AS fecha
            FROM read_csv('{ruta}', header=true, all_varchar=true)
            WHERE upper(trim(venta_id)) <> 'TOTAL GENERAL'
        )
        SELECT * FROM limpio
        WHERE venta_id IS NOT NULL
        QUALIFY ROW_NUMBER() OVER (PARTITION BY venta_id ORDER BY fecha DESC) = 1
        ORDER BY venta_id
    '''
    return a_arrow(con.sql(sql))

def upsert_delta(ruta, tabla, clave):
    ruta = str(ruta)
    if not DeltaTable.is_deltatable(ruta):
        write_deltalake(ruta, tabla)
        print(f' creada: {ruta} ({tabla.num_rows} filas)')
        return
        
    dt = DeltaTable(ruta)
    resultado = (
    dt.merge(
        source=tabla,
        predicate=f't.{clave} = s.{clave}',
        source_alias='s',
        target_alias='t',
    )
        .when_matched_update_all()
        .when_not_matched_insert_all()
        .execute()
    )
    print(f' merge en {ruta}: {resultado}')

def bronze_a_silver(con):
    print('Bronze → Silver')
    upsert_delta(SILVER / 'clientes', limpiar_clientes(con), 'cliente_id')
    upsert_delta(SILVER / 'ventas', limpiar_ventas(con), 'venta_id')



def main():
    con = duckdb.connect()
    problemas = validar_esquema(con)
    if problemas:
        cuarentena_alerta(problemas)
    bronze_a_silver(con)
    print('Esquema OK')

if __name__ == '__main__':
    main()