"""Crea la base de datos desde cero.

Uso:
    python app/init_db.py
"""

from database import RUTA_DB, crear_tablas, obtener_conexion


def main():
    # Nunca sobrescribir una base de datos existente sin confirmación
    if RUTA_DB.exists():
        print(f"Ya existe una base de datos en: {RUTA_DB}")
        respuesta = input("¿Deseas reemplazarla? Se perderán los datos (s/N): ")
        if respuesta.strip().lower() != "s":
            print("Operación cancelada. No se modificó nada.")
            return

    conexion = obtener_conexion()
    crear_tablas(conexion)
    conexion.close()

    print(f"Base de datos creada correctamente en: {RUTA_DB}")
    print("Tablas creadas: productos (con columna imagen), movimientos")
    print("Si ya tenías una base anterior, usa: python app/migrar_db.py")


if __name__ == "__main__":
    main()
