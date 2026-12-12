import argparse # Leer argumentos en consola
import csv # Escritor de archivos CSV's
from pathlib import Path 

RAIZ = Path(__file__).resolve().parent
BRONZE = RAIZ / 'r2_bucket' / 'bronze'
FILA_TOTAL_CLIENTES = ['TOTAL GENERAL', '', '', '']

def leer_argumentos():
    parser = argparse.ArgumentParser(description='Genera CSV crudos en bronze/')
    parser.add_argument(
        '--modo',
        required=True,
        choices=['inicial', 'actualizacion', 'error_esquema'],
        help='Escenario a simular'
    )
    return parser.parse_args()

def escribir_csv(nombre_archivo, filas):
    BRONZE.mkdir(parents=True, exist_ok=True)
    ruta = BRONZE / nombre_archivo
    with open(ruta, 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerows(filas)
    print(f' escrito: {ruta.relative_to(RAIZ)} ({len(filas) - 1} filas de datos)')


def generar_clientes(modo):
    encabezado = ['cliente', 'nombre', 'correo', 'ciudad']
    if modo == 'actualizacion':
        u1 = ['1', ' USUARIO1', ' nuevo.usuario1@MAIL.com ', 'SAN JOSÉ ']
        u2 = ['2', 'uSuArIo2 ', ' Usuario2@Mail.com', ' Heredia']
        return [encabezado, u1, u2, u2, FILA_TOTAL_CLIENTES]
    u1 = ['1', ' usuario1 ', ' USUARIO1@Mail.com ', ' san josé ']
    return [encabezado, u1, u1, FILA_TOTAL_CLIENTES]

def generar_ventas(modo):
    nombre_monto = 'total_venta' if modo == 'error_esquema' else 'monto'
    encabezado = ['venta_id', 'cliente_id', 'producto', nombre_monto, 'fecha']
    if modo == 'actualizacion':
        v104 = ['104', '2', ' Teclado ', '45.50', '2026-12-05']
        v105 = ['105', '1', 'cable USB', ' 9.99 ', '2026-12-06']
        return [encabezado, v104, v105, v105, ['TOTAL GENERAL', '', '', '55.49', '']]
    v101 = ['101', '1', ' teclado ', ' 45.50 ', '2026-12-01']
    v102 = ['102', '1', 'MOUSE', '20.00', '2026-12-02']
    v103 = ['103', '1', ' monitor', ' 199.99', '2026-12-03']
    return [encabezado, v101, v102, v103, v102, ['TOTAL GENERAL', '', '', '265.49', '']]

def main():
    args = leer_argumentos()
    print(f'Modo: {args.modo}')
    escribir_csv('clientes.csv', generar_clientes(args.modo))
    escribir_csv('ventas.csv', generar_ventas(args.modo))
    
if __name__ == '__main__':
    main()