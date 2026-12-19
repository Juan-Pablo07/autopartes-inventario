"""Agrega la columna imagen a una base de datos existente.

Uso:
    python app/migrar_db.py

Antes de modificar crea un respaldo en data/ y pide confirmación.
"""

import shutil
import sys
from datetime import datetime

from database import RUTA_DB, agregar_columna_imagen, obtener_conexion

# Asegurar que los textos en español se impriman sin errores en Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _contar_datos(conexion):
    """Devuelve cuántos productos y movimientos hay en la base."""
    productos = conexion.execute("SELECT COUNT(*) FROM productos").fetchone()[0]
    movimientos = conexion.execute("SELECT COUNT(*) FROM movimientos").fetchone()[0]
    return productos, movimientos


def main():
    if not RUTA_DB.exists():
        print("No existe la base de datos.")
        print("Primero ejecuta: python app/init_db.py")
        return

    conexion = obtener_conexion()
    try:
        columnas = [fila[1] for fila in conexion.execute("PRAGMA table_info(productos)")]
        if "imagen" in columnas:
            print("La columna imagen ya existe. No hay nada que migrar.")
            return

        # Respaldo previo a la migración
        marca = datetime.now().strftime("%Y%m%d_%H%M%S")
        respaldo = RUTA_DB.with_name(f"autopartes_antes_de_imagen_{marca}.db")
        shutil.copy2(RUTA_DB, respaldo)
        print(f"Respaldo creado en: {respaldo}")

        antes = _contar_datos(conexion)
        print(f"Datos actuales: {antes[0]} productos y {antes[1]} movimientos.")
        respuesta = input("¿Agregar la columna imagen? (s/N): ")
        if respuesta.strip().lower() != "s":
            print("Operación cancelada. La base de datos no se modificó.")
            return

        agregar_columna_imagen(conexion)
        despues = _contar_datos(conexion)

        if antes == despues:
            print(
                f"Migración completada: {despues[0]} productos y "
                f"{despues[1]} movimientos conservados."
            )
        else:
            print("Aviso: los conteos cambiaron. Revisa el respaldo antes de continuar.")
    finally:
        conexion.close()


if __name__ == "__main__":
    main()
