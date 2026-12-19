"""Prueba las funciones de app/inventario.py sobre una copia temporal de la base.

Uso:
    python app/probar_inventario.py

La base de datos real (data/autopartes.db) no se modifica.
"""

import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

import inventario
from database import RUTA_DB, crear_tablas
from datos_ejemplo import PRODUCTOS_EJEMPLO

# Asegurar que los textos en español se impriman sin errores en Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SKU_PRUEBA = "ACC-0002"


# ---------------------------------------------------------------------------
# Utilidades de prueba
# ---------------------------------------------------------------------------

def verificar(condicion, mensaje):
    """Lanza un error si la condición no se cumple."""
    if not condicion:
        raise AssertionError(mensaje)


def esperar_error(funcion, fragmento):
    """Verifica que la función lance ValueError con el mensaje esperado."""
    try:
        funcion()
    except ValueError as error:
        if fragmento.lower() not in str(error).lower():
            raise AssertionError(
                f"El mensaje no menciona '{fragmento}'. Mensaje recibido: {error}"
            )
        return
    raise AssertionError("Se esperaba un error y no ocurrió.")


def preparar_copia_temporal(directorio):
    """Copia la base real a una carpeta temporal y devuelve la conexión."""
    ruta_copia = Path(directorio) / "autopartes_prueba.db"

    if RUTA_DB.exists():
        shutil.copy2(RUTA_DB, ruta_copia)
        print(f"Copia temporal de la base: {ruta_copia}\n")
    else:
        # Si aún no existe la base real, se crea una vacía solo para las pruebas
        conexion = sqlite3.connect(ruta_copia)
        crear_tablas(conexion)
        conexion.close()
        print("No existía la base de datos real; se usó una vacía para las pruebas.\n")

    conexion = sqlite3.connect(ruta_copia)
    conexion.execute("PRAGMA foreign_keys = ON")
    return conexion


def asegurar_datos_ejemplo(conexion):
    """Carga los productos de ejemplo que falten en la copia temporal."""
    for producto in PRODUCTOS_EJEMPLO:
        if inventario.obtener_producto_por_sku(producto["sku"], conexion) is None:
            inventario.agregar_producto(producto, conexion)


# ---------------------------------------------------------------------------
# Pruebas de cada función
# ---------------------------------------------------------------------------

def probar_busqueda(conexion):
    """Buscar productos por marca, categoría y sin importar mayúsculas."""
    resultados = inventario.buscar_productos("PILOT", conexion)
    verificar(len(resultados) >= 2, "La búsqueda por marca 'PILOT' no encontró productos.")
    verificar(
        all("pilot" in producto["marca"].lower() for producto in resultados),
        "La búsqueda devolvió productos de otra marca.",
    )

    resultados = inventario.buscar_productos("escape", conexion)
    verificar(
        any(producto["sku"] == "ESC-0001" for producto in resultados),
        "La búsqueda por categoría 'escape' no encontró ESC-0001.",
    )


def probar_obtener_por_sku(conexion):
    """Obtener un producto existente y uno inexistente."""
    producto = inventario.obtener_producto_por_sku("ESC-0001", conexion)
    verificar(producto is not None, "No se encontró el producto ESC-0001.")
    verificar(producto["sku"] == "ESC-0001", "El SKU devuelto no coincide.")

    verificar(
        inventario.obtener_producto_por_sku("NO-EXISTE", conexion) is None,
        "Se esperaba None para un SKU inexistente.",
    )


def probar_agregar_producto(conexion):
    """Agregar un producto nuevo con stock inicial."""
    producto_id = inventario.agregar_producto(
        {
            "sku": SKU_PRUEBA,
            "nombre": "Perilla de palanca de velocidades",
            "descripcion": "Perilla deportiva universal.",
            "categoria": "Interior",
            "marca": "AutoStyle",
            "compatibilidad": "Universal",
            "precio_costo": 150,
            "precio_venta": 260,
            "stock_actual": 5,
            "stock_minimo": 2,
        },
        conexion,
    )
    verificar(producto_id is not None, "No se devolvió el id del producto nuevo.")

    producto = inventario.obtener_producto_por_sku(SKU_PRUEBA, conexion)
    verificar(producto["stock_actual"] == 5, "El stock inicial no se guardó.")

    movimientos = inventario.listar_movimientos(SKU_PRUEBA, conexion)
    verificar(len(movimientos) == 1, "No se registró el movimiento inicial.")
    verificar(
        movimientos[0]["motivo"] == "Inventario inicial",
        "El motivo del movimiento inicial no es 'Inventario inicial'.",
    )


def probar_sku_duplicado(conexion):
    """El mismo SKU no debe poder insertarse dos veces."""
    esperar_error(
        lambda: inventario.agregar_producto(
            {
                "sku": SKU_PRUEBA,
                "nombre": "Producto repetido",
                "precio_costo": 10,
                "precio_venta": 20,
            },
            conexion,
        ),
        "ya existe",
    )


def probar_precio_invalido(conexion):
    """El precio de venta debe ser mayor al de costo."""
    esperar_error(
        lambda: inventario.agregar_producto(
            {
                "sku": "ACC-0099",
                "nombre": "Producto con precio inválido",
                "precio_costo": 100,
                "precio_venta": 100,
            },
            conexion,
        ),
        "precio de venta",
    )


def probar_stock_negativo(conexion):
    """El stock no puede ser negativo."""
    esperar_error(
        lambda: inventario.agregar_producto(
            {
                "sku": "ACC-0098",
                "nombre": "Producto con stock negativo",
                "precio_costo": 10,
                "precio_venta": 20,
                "stock_actual": -1,
            },
            conexion,
        ),
        "negativo",
    )


def probar_entrada(conexion):
    """Una entrada debe sumar stock y guardar el movimiento."""
    nuevo_stock = inventario.registrar_entrada(SKU_PRUEBA, 3, "Compra a proveedor", conexion)
    verificar(nuevo_stock == 8, f"El stock tras la entrada debería ser 8 y es {nuevo_stock}.")

    movimientos = inventario.listar_movimientos(SKU_PRUEBA, conexion)
    verificar(movimientos[0]["tipo"] == "entrada", "El último movimiento no es una entrada.")
    verificar(movimientos[0]["cantidad"] == 3, "La cantidad de la entrada no coincide.")


def probar_salida(conexion):
    """Una salida debe restar stock y guardar el movimiento."""
    nuevo_stock = inventario.registrar_salida(SKU_PRUEBA, 2, "Venta en mostrador", conexion)
    verificar(nuevo_stock == 6, f"El stock tras la salida debería ser 6 y es {nuevo_stock}.")

    movimientos = inventario.listar_movimientos(SKU_PRUEBA, conexion)
    verificar(movimientos[0]["tipo"] == "salida", "El último movimiento no es una salida.")


def probar_salida_mayor_al_stock(conexion):
    """Una salida mayor al stock debe rechazarse sin cambiar nada."""
    movimientos_antes = len(inventario.listar_movimientos(SKU_PRUEBA, conexion))

    esperar_error(
        lambda: inventario.registrar_salida(SKU_PRUEBA, 999, "Venta imposible", conexion),
        "stock suficiente",
    )

    producto = inventario.obtener_producto_por_sku(SKU_PRUEBA, conexion)
    verificar(producto["stock_actual"] == 6, "El stock cambió aunque la salida fue rechazada.")

    movimientos_despues = len(inventario.listar_movimientos(SKU_PRUEBA, conexion))
    verificar(
        movimientos_antes == movimientos_despues,
        "Se guardó un movimiento aunque la salida fue rechazada.",
    )


def probar_cantidad_invalida(conexion):
    """La cantidad debe ser un entero mayor a 0."""
    esperar_error(
        lambda: inventario.registrar_entrada(SKU_PRUEBA, 0, "Cantidad cero", conexion),
        "entero mayor",
    )
    esperar_error(
        lambda: inventario.registrar_salida(SKU_PRUEBA, 1.5, "Cantidad decimal", conexion),
        "entero mayor",
    )


def probar_producto_inexistente(conexion):
    """Entradas y salidas de un SKU inexistente deben dar error."""
    esperar_error(
        lambda: inventario.registrar_entrada("NO-EXISTE", 1, "Prueba", conexion),
        "no existe",
    )
    esperar_error(
        lambda: inventario.registrar_salida("NO-EXISTE", 1, "Prueba", conexion),
        "no existe",
    )


def probar_stock_bajo(conexion):
    """Deben aparecer los productos con stock igual o menor al mínimo."""
    productos = inventario.listar_stock_bajo(conexion)
    skus = [producto["sku"] for producto in productos]

    verificar("CAR-0001" in skus, "CAR-0001 debería aparecer en stock bajo.")
    verificar("INT-0002" in skus, "INT-0002 debería aparecer en stock bajo.")
    verificar(
        all(p["stock_actual"] <= p["stock_minimo"] for p in productos),
        "Hay productos con stock por encima del mínimo en la lista.",
    )


def probar_historial_movimientos(conexion):
    """El historial debe venir del más reciente al más antiguo."""
    movimientos = inventario.listar_movimientos(SKU_PRUEBA, conexion)

    verificar(len(movimientos) == 3, f"Se esperaban 3 movimientos y hay {len(movimientos)}.")
    verificar(movimientos[0]["tipo"] == "salida", "El movimiento más reciente no es la salida.")
    verificar(
        movimientos[-1]["motivo"] == "Inventario inicial",
        "El movimiento más antiguo no es el inventario inicial.",
    )


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------

PRUEBAS = [
    ("Búsqueda por marca y categoría", probar_busqueda),
    ("Obtener producto por SKU", probar_obtener_por_sku),
    ("Agregar producto con stock inicial", probar_agregar_producto),
    ("SKU duplicado rechazado", probar_sku_duplicado),
    ("Precio de venta inválido rechazado", probar_precio_invalido),
    ("Stock negativo rechazado", probar_stock_negativo),
    ("Entrada de stock correcta", probar_entrada),
    ("Salida de stock correcta", probar_salida),
    ("Salida mayor al stock rechazada", probar_salida_mayor_al_stock),
    ("Cantidad inválida rechazada", probar_cantidad_invalida),
    ("Producto inexistente rechazado", probar_producto_inexistente),
    ("Listado de stock bajo", probar_stock_bajo),
    ("Historial de movimientos ordenado", probar_historial_movimientos),
]


def main():
    with tempfile.TemporaryDirectory() as directorio:
        conexion = preparar_copia_temporal(directorio)
        try:
            asegurar_datos_ejemplo(conexion)

            exitosas = 0
            for nombre, prueba in PRUEBAS:
                try:
                    prueba(conexion)
                    print(f"[PASÓ] {nombre}")
                    exitosas += 1
                except Exception as error:
                    print(f"[FALLÓ] {nombre}: {error}")
        finally:
            conexion.close()

    print(f"\nResultado: {exitosas} de {len(PRUEBAS)} pruebas pasaron.")
    print("La base de datos real no fue modificada.")


if __name__ == "__main__":
    main()
