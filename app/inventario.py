"""Funciones para manejar el inventario de la tienda de autopartes.

Todas las funciones aceptan una conexión opcional (`conexion=`) para poder
trabajar sobre una copia de la base de datos, por ejemplo en las pruebas.
"""

from database import obtener_conexion

# Campos que se devuelven en las consultas de productos
CAMPOS_PRODUCTO = (
    "id, sku, nombre, descripcion, categoria, marca, compatibilidad, imagen, "
    "precio_costo, precio_venta, stock_actual, stock_minimo, "
    "fecha_creacion"
)


# ---------------------------------------------------------------------------
# Funciones auxiliares
# ---------------------------------------------------------------------------

def _abrir_conexion(conexion):
    """Devuelve (conexión, creada): usa la recibida o abre una nueva."""
    if conexion is not None:
        return conexion, False
    return obtener_conexion(), True


def _cerrar_si_es_propia(conexion, creada):
    """Cierra la conexión solo si la abrió esta función."""
    if creada:
        conexion.close()


def _filas_a_diccionarios(cursor, filas):
    """Convierte las filas de un cursor en una lista de diccionarios."""
    columnas = [columna[0] for columna in cursor.description]
    return [dict(zip(columnas, fila)) for fila in filas]


def _validar_cantidad(cantidad):
    """La cantidad debe ser un entero mayor a 0."""
    if isinstance(cantidad, bool) or not isinstance(cantidad, int) or cantidad <= 0:
        raise ValueError("La cantidad debe ser un número entero mayor a 0.")


def _validar_numero(valor, nombre_campo):
    """Los precios deben ser números mayores o iguales a 0."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor < 0:
        raise ValueError(f"El campo {nombre_campo} no puede ser negativo.")


def _buscar_producto(conexion, sku):
    """Devuelve el producto con ese SKU como diccionario, o None si no existe."""
    cursor = conexion.execute(
        f"SELECT {CAMPOS_PRODUCTO} FROM productos WHERE sku = ?", (sku,)
    )
    fila = cursor.fetchone()
    if fila is None:
        return None
    columnas = [columna[0] for columna in cursor.description]
    return dict(zip(columnas, fila))


# ---------------------------------------------------------------------------
# 1. Agregar producto
# ---------------------------------------------------------------------------

def agregar_producto(datos, conexion=None):
    """Inserta un producto nuevo y devuelve su id.

    Valida SKU único, precios válidos y stock no negativo.
    Si el stock inicial es mayor a 0, registra el movimiento "Inventario inicial".
    """
    conexion, creada = _abrir_conexion(conexion)
    try:
        sku = str(datos.get("sku", "")).strip().upper()
        nombre = str(datos.get("nombre", "")).strip()

        if not sku:
            raise ValueError("El SKU es obligatorio.")
        if not nombre:
            raise ValueError("El nombre del producto es obligatorio.")

        precio_costo = datos.get("precio_costo", 0)
        precio_venta = datos.get("precio_venta", 0)
        stock_actual = datos.get("stock_actual", 0)
        stock_minimo = datos.get("stock_minimo", 0)

        _validar_numero(precio_costo, "precio_costo")
        _validar_numero(precio_venta, "precio_venta")
        _validar_numero(stock_actual, "stock_actual")
        _validar_numero(stock_minimo, "stock_minimo")

        if precio_venta <= precio_costo:
            raise ValueError("El precio de venta debe ser mayor al precio de costo.")
        if not isinstance(stock_actual, int) or not isinstance(stock_minimo, int):
            raise ValueError("El stock debe ser un número entero.")

        # Validar que el SKU no exista antes de insertar
        if _buscar_producto(conexion, sku) is not None:
            raise ValueError(f"El SKU {sku} ya existe.")

        # Insertar producto y, si hay stock, su movimiento inicial en una sola transacción
        with conexion:
            cursor = conexion.execute(
                """
                INSERT INTO productos (
                    sku, nombre, descripcion, categoria, marca, compatibilidad,
                    imagen, precio_costo, precio_venta, stock_actual, stock_minimo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sku,
                    nombre,
                    datos.get("descripcion", ""),
                    datos.get("categoria", ""),
                    datos.get("marca", ""),
                    datos.get("compatibilidad", ""),
                    datos.get("imagen", "") or "",
                    precio_costo,
                    precio_venta,
                    stock_actual,
                    stock_minimo,
                ),
            )
            producto_id = cursor.lastrowid

            if stock_actual > 0:
                conexion.execute(
                    """
                    INSERT INTO movimientos (producto_id, tipo, cantidad, motivo)
                    VALUES (?, 'entrada', ?, 'Inventario inicial')
                    """,
                    (producto_id, stock_actual),
                )

        return producto_id
    finally:
        _cerrar_si_es_propia(conexion, creada)


# ---------------------------------------------------------------------------
# 2. Buscar productos
# ---------------------------------------------------------------------------

def buscar_productos(texto, conexion=None):
    """Busca productos por SKU, nombre, categoría o marca (parcial, sin mayúsculas)."""
    conexion, creada = _abrir_conexion(conexion)
    try:
        patron = f"%{str(texto).strip()}%"
        cursor = conexion.execute(
            f"""
            SELECT {CAMPOS_PRODUCTO}
            FROM productos
            WHERE sku LIKE ? COLLATE NOCASE
               OR nombre LIKE ? COLLATE NOCASE
               OR categoria LIKE ? COLLATE NOCASE
               OR marca LIKE ? COLLATE NOCASE
            ORDER BY nombre
            """,
            (patron, patron, patron, patron),
        )
        return _filas_a_diccionarios(cursor, cursor.fetchall())
    finally:
        _cerrar_si_es_propia(conexion, creada)


# ---------------------------------------------------------------------------
# 3. Obtener producto por SKU
# ---------------------------------------------------------------------------

def obtener_producto_por_sku(sku, conexion=None):
    """Devuelve el producto con ese SKU exacto, o None si no existe."""
    conexion, creada = _abrir_conexion(conexion)
    try:
        return _buscar_producto(conexion, str(sku).strip().upper())
    finally:
        _cerrar_si_es_propia(conexion, creada)


# ---------------------------------------------------------------------------
# 4. Actualizar la foto del producto
# ---------------------------------------------------------------------------

def actualizar_imagen(sku, imagen, conexion=None):
    """Guarda el nombre del archivo de foto del producto y lo devuelve."""
    conexion, creada = _abrir_conexion(conexion)
    try:
        sku = str(sku).strip().upper()
        producto = _buscar_producto(conexion, sku)
        if producto is None:
            raise ValueError(f"No existe un producto con el SKU {sku}.")

        with conexion:
            conexion.execute(
                "UPDATE productos SET imagen = ? WHERE id = ?",
                (imagen, producto["id"]),
            )
        return imagen
    finally:
        _cerrar_si_es_propia(conexion, creada)


# ---------------------------------------------------------------------------
# 5. Registrar entrada de stock
# ---------------------------------------------------------------------------

def registrar_entrada(sku, cantidad, motivo, conexion=None):
    """Suma stock y guarda el movimiento de entrada. Devuelve el nuevo stock."""
    _validar_cantidad(cantidad)

    conexion, creada = _abrir_conexion(conexion)
    try:
        sku = str(sku).strip().upper()
        producto = _buscar_producto(conexion, sku)
        if producto is None:
            raise ValueError(f"No existe un producto con el SKU {sku}.")

        producto_id = producto["id"]

        # Actualizar stock y guardar el movimiento en una sola transacción
        with conexion:
            conexion.execute(
                "UPDATE productos SET stock_actual = stock_actual + ? WHERE id = ?",
                (cantidad, producto_id),
            )
            conexion.execute(
                """
                INSERT INTO movimientos (producto_id, tipo, cantidad, motivo)
                VALUES (?, 'entrada', ?, ?)
                """,
                (producto_id, cantidad, motivo),
            )
            nuevo_stock = conexion.execute(
                "SELECT stock_actual FROM productos WHERE id = ?", (producto_id,)
            ).fetchone()[0]

        return nuevo_stock
    finally:
        _cerrar_si_es_propia(conexion, creada)


# ---------------------------------------------------------------------------
# 6. Registrar salida de stock
# ---------------------------------------------------------------------------

def registrar_salida(sku, cantidad, motivo, conexion=None):
    """Resta stock y guarda el movimiento de salida. Devuelve el nuevo stock.

    Si no hay stock suficiente, rechaza la operación sin cambiar nada.
    """
    _validar_cantidad(cantidad)

    conexion, creada = _abrir_conexion(conexion)
    try:
        sku = str(sku).strip().upper()
        producto = _buscar_producto(conexion, sku)
        if producto is None:
            raise ValueError(f"No existe un producto con el SKU {sku}.")

        producto_id = producto["id"]
        stock_actual = producto["stock_actual"]

        if cantidad > stock_actual:
            raise ValueError(
                f"No hay stock suficiente para el SKU {sku}. "
                f"Disponible: {stock_actual}, solicitado: {cantidad}."
            )

        # Actualizar stock y guardar el movimiento en una sola transacción
        with conexion:
            cursor = conexion.execute(
                """
                UPDATE productos
                SET stock_actual = stock_actual - ?
                WHERE id = ? AND stock_actual >= ?
                """,
                (cantidad, producto_id, cantidad),
            )
            # Si otra operación cambió el stock, no se actualiza nada
            if cursor.rowcount == 0:
                raise ValueError(
                    f"No hay stock suficiente para el SKU {sku}."
                )

            conexion.execute(
                """
                INSERT INTO movimientos (producto_id, tipo, cantidad, motivo)
                VALUES (?, 'salida', ?, ?)
                """,
                (producto_id, cantidad, motivo),
            )
            nuevo_stock = conexion.execute(
                "SELECT stock_actual FROM productos WHERE id = ?", (producto_id,)
            ).fetchone()[0]

        return nuevo_stock
    finally:
        _cerrar_si_es_propia(conexion, creada)


# ---------------------------------------------------------------------------
# 7. Listar productos con stock bajo
# ---------------------------------------------------------------------------

def listar_stock_bajo(conexion=None):
    """Devuelve los productos cuyo stock actual es menor o igual al mínimo."""
    conexion, creada = _abrir_conexion(conexion)
    try:
        cursor = conexion.execute(
            f"""
            SELECT {CAMPOS_PRODUCTO}
            FROM productos
            WHERE stock_actual <= stock_minimo
            ORDER BY stock_actual
            """
        )
        return _filas_a_diccionarios(cursor, cursor.fetchall())
    finally:
        _cerrar_si_es_propia(conexion, creada)


# ---------------------------------------------------------------------------
# 8. Listar movimientos de un producto
# ---------------------------------------------------------------------------

def listar_movimientos(sku, conexion=None):
    """Devuelve el historial de movimientos del producto, del más reciente al más antiguo."""
    conexion, creada = _abrir_conexion(conexion)
    try:
        sku = str(sku).strip().upper()
        producto = _buscar_producto(conexion, sku)
        if producto is None:
            raise ValueError(f"No existe un producto con el SKU {sku}.")

        cursor = conexion.execute(
            """
            SELECT id, producto_id, tipo, cantidad, motivo, fecha
            FROM movimientos
            WHERE producto_id = ?
            ORDER BY fecha DESC, id DESC
            """,
            (producto["id"],),
        )
        return _filas_a_diccionarios(cursor, cursor.fetchall())
    finally:
        _cerrar_si_es_propia(conexion, creada)
