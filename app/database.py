"""Conexión y creación de las tablas de la base de datos SQLite."""

import sqlite3
from pathlib import Path

# Ruta de la base de datos: data/autopartes.db (relativa a la raíz del proyecto)
RUTA_DB = Path(__file__).resolve().parent.parent / "data" / "autopartes.db"


def obtener_conexion():
    """Abre la conexión con la base de datos y activa las claves foráneas."""
    RUTA_DB.parent.mkdir(parents=True, exist_ok=True)
    conexion = sqlite3.connect(RUTA_DB)
    conexion.execute("PRAGMA foreign_keys = ON")
    return conexion


def crear_tablas(conexion):
    """Crea las tablas productos y movimientos si no existen."""

    # Tabla de productos: cada pieza del inventario
    conexion.execute(
        """
        CREATE TABLE IF NOT EXISTS productos (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            sku             TEXT    NOT NULL UNIQUE,   -- código único de la pieza
            nombre          TEXT    NOT NULL,
            descripcion     TEXT,
            categoria       TEXT,
            marca           TEXT,
            compatibilidad  TEXT,                      -- marcas/modelos de vehículo
            imagen          TEXT,                      -- nombre del archivo de la foto
            precio_costo    REAL    NOT NULL DEFAULT 0,
            precio_venta    REAL    NOT NULL DEFAULT 0,
            stock_actual    INTEGER NOT NULL DEFAULT 0,
            stock_minimo    INTEGER NOT NULL DEFAULT 0,
            fecha_creacion  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
        )
        """
    )

    # Índice para buscar productos por SKU de forma rápida
    conexion.execute(
        "CREATE INDEX IF NOT EXISTS idx_productos_sku ON productos (sku)"
    )

    # Tabla de movimientos: entradas y salidas de stock
    conexion.execute(
        """
        CREATE TABLE IF NOT EXISTS movimientos (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id INTEGER NOT NULL,
            tipo        TEXT    NOT NULL CHECK (tipo IN ('entrada', 'salida')),
            cantidad    INTEGER NOT NULL CHECK (cantidad > 0),
            motivo      TEXT,
            fecha       TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (producto_id) REFERENCES productos (id)
        )
        """
    )

    # Índice para consultar los movimientos de un producto
    conexion.execute(
        "CREATE INDEX IF NOT EXISTS idx_movimientos_producto "
        "ON movimientos (producto_id)"
    )

    conexion.commit()


def agregar_columna_imagen(conexion):
    """Agrega la columna imagen a una base anterior, sin borrar datos.

    Devuelve True si la columna se agregó y False si ya existía.
    """
    columnas = [fila[1] for fila in conexion.execute("PRAGMA table_info(productos)")]
    if "imagen" in columnas:
        return False
    conexion.execute("ALTER TABLE productos ADD COLUMN imagen TEXT")
    conexion.commit()
    return True
