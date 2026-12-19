"""Carga productos de ejemplo en la base de datos.

Uso:
    python app/datos_ejemplo.py

Si un SKU ya existe, el producto se salta sin generar error.
"""

from database import RUTA_DB, obtener_conexion

# Catálogo de ejemplo: accesorios para vehículos (precios en pesos)
PRODUCTOS_EJEMPLO = [
    {
        "sku": "ESC-0001",
        "nombre": "Mufla deportiva en acero inoxidable",
        "descripcion": "Mufla deportiva universal con sonido grave y acabado en acero inoxidable.",
        "categoria": "Escape",
        "marca": "Walker",
        "compatibilidad": "Universal",
        "precio_costo": 1200.00,
        "precio_venta": 1890.00,
        "stock_actual": 6,
        "stock_minimo": 2,
    },
    {
        "sku": "CAR-0001",
        "nombre": "Bumper delantero",
        "descripcion": "Bumper delantero de plástico reforzado, listo para pintar.",
        "categoria": "Carrocería",
        "marca": "Pilot",
        "compatibilidad": "Toyota Corolla 2014-2019",
        "precio_costo": 1500.00,
        "precio_venta": 2290.00,
        "stock_actual": 2,
        "stock_minimo": 3,  # Stock por debajo del mínimo
    },
    {
        "sku": "ARO-0001",
        "nombre": "Juego de aros (rines) de 15 pulgadas",
        "descripcion": "Juego de 4 aros de aluminio de 15 pulgadas con diseño de 5 birlos.",
        "categoria": "Aros y llantas",
        "marca": "Konig",
        "compatibilidad": "Universal 4x100 / 4x114.3 (Honda Civic, Toyota Corolla, Nissan Sentra)",
        "precio_costo": 4800.00,
        "precio_venta": 6890.00,
        "stock_actual": 3,
        "stock_minimo": 1,
    },
    {
        "sku": "INT-0001",
        "nombre": "Forro de cinturón de seguridad",
        "descripcion": "Par de forros acolchados para cinturón de seguridad, color negro.",
        "categoria": "Interior",
        "marca": "AutoStyle",
        "compatibilidad": "Universal",
        "precio_costo": 120.00,
        "precio_venta": 199.00,
        "stock_actual": 12,
        "stock_minimo": 4,
    },
    {
        "sku": "ACC-0001",
        "nombre": "Tapavalvulas de llantas (juego de 4)",
        "descripcion": "Juego de 4 tapavalvulas metálicos con rosca estándar.",
        "categoria": "Accesorios",
        "marca": "Michelin",
        "compatibilidad": "Universal",
        "precio_costo": 45.00,
        "precio_venta": 89.00,
        "stock_actual": 20,
        "stock_minimo": 10,
    },
    {
        "sku": "INT-0002",
        "nombre": "Alfombras o tapetes para piso",
        "descripcion": "Juego de 4 tapetes de goma antiderrapante para piso del vehículo.",
        "categoria": "Interior",
        "marca": "3M",
        "compatibilidad": "Nissan Sentra 2013-2019",
        "precio_costo": 550.00,
        "precio_venta": 890.00,
        "stock_actual": 2,
        "stock_minimo": 2,  # Stock igual al mínimo
    },
    {
        "sku": "CAR-0002",
        "nombre": "Par de espejos laterales",
        "descripcion": "Par de espejos laterales exteriores con ajuste manual.",
        "categoria": "Carrocería",
        "marca": "Pilot",
        "compatibilidad": "Hyundai Accent 2012-2017",
        "precio_costo": 700.00,
        "precio_venta": 1150.00,
        "stock_actual": 4,
        "stock_minimo": 2,
    },
]


def sku_existe(conexion, sku):
    """Devuelve True si el SKU ya está registrado en la tabla productos."""
    fila = conexion.execute(
        "SELECT 1 FROM productos WHERE sku = ?", (sku,)
    ).fetchone()
    return fila is not None


def main():
    # Si no hay base de datos, avisar que primero hay que crearla
    if not RUTA_DB.exists():
        print("No existe la base de datos.")
        print("Primero ejecuta: python app/init_db.py")
        return

    conexion = obtener_conexion()

    insertados = 0
    saltados = 0

    for producto in PRODUCTOS_EJEMPLO:
        sku = producto["sku"]

        # Validar que el SKU no exista antes de insertar
        if sku_existe(conexion, sku):
            print(f"SKU {sku} ya existe, se salta.")
            saltados += 1
            continue

        cursor = conexion.execute(
            """
            INSERT INTO productos (
                sku, nombre, descripcion, categoria, marca, compatibilidad,
                precio_costo, precio_venta, stock_actual, stock_minimo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sku,
                producto["nombre"],
                producto["descripcion"],
                producto["categoria"],
                producto["marca"],
                producto["compatibilidad"],
                producto["precio_costo"],
                producto["precio_venta"],
                producto["stock_actual"],
                producto["stock_minimo"],
            ),
        )
        producto_id = cursor.lastrowid

        # Registrar la entrada de inventario inicial para ese producto
        conexion.execute(
            """
            INSERT INTO movimientos (producto_id, tipo, cantidad, motivo)
            VALUES (?, 'entrada', ?, 'Inventario inicial')
            """,
            (producto_id, producto["stock_actual"]),
        )

        print(f"SKU {sku} insertado.")
        insertados += 1

    conexion.commit()
    conexion.close()

    print(f"\nResumen: {insertados} productos insertados, {saltados} saltados.")


if __name__ == "__main__":
    main()
