"""Prueba las fotos de productos con el cliente de pruebas de Flask.

Uso:
    python app/probar_web.py

Trabaja sobre una copia temporal de la base y una carpeta temporal de fotos:
no modifica data/autopartes.db ni app/static/fotos/.
"""

import io
import shutil
import sys
import tempfile
from pathlib import Path

import database
import inventario
import web

# Asegurar que los textos en español se impriman sin errores en Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Cabeceras mínimas válidas para probar la validación de imágenes
PNG_VALIDO = b"\x89PNG\r\n\x1a\n" + b"0" * 100
JPG_VALIDO = b"\xff\xd8\xff\xe0" + b"0" * 100


def verificar(condicion, mensaje):
    """Lanza un error si la condición no se cumple."""
    if not condicion:
        raise AssertionError(mensaje)


def preparar_cliente(directorio):
    """Copia la base real a una carpeta temporal y devuelve el cliente Flask."""
    ruta_copia = Path(directorio) / "autopartes_prueba.db"
    shutil.copy2(database.RUTA_DB, ruta_copia)
    database.RUTA_DB = ruta_copia

    # Las fotos se guardan en una carpeta temporal, no en la del proyecto
    web.FOTOS_DIR = Path(directorio) / "fotos"
    web.FOTOS_DIR.mkdir(parents=True, exist_ok=True)

    web.app.config.update(TESTING=True)
    return web.app.test_client()


def datos_producto(sku, categoria="Interior"):
    """Datos mínimos para dar de alta un producto de prueba."""
    return {
        "sku": sku,
        "nombre": f"Producto {sku}",
        "descripcion": "Producto de prueba",
        "categoria": categoria,
        "marca": "Prueba",
        "compatibilidad": "Universal",
        "precio_costo": 10,
        "precio_venta": 20,
        "stock_actual": 1,
        "stock_minimo": 0,
    }


def probar_provisional(cliente):
    """Sin foto se muestra la imagen provisional de la categoría."""
    respuesta = cliente.get("/")
    html = respuesta.get_data(as_text=True)
    verificar(respuesta.status_code == 200, "El inventario no respondió 200.")
    verificar(
        "/static/provisionales/escape.svg" in html,
        "No se muestra la imagen provisional de Escape.",
    )
    verificar(
        "/static/provisionales/carroceria.svg" in html,
        "No se muestra la imagen provisional de Carrocería.",
    )

    detalle = cliente.get("/producto/INT-0001").get_data(as_text=True)
    verificar(
        "/static/provisionales/interior.svg" in detalle,
        "El detalle no muestra la imagen provisional de Interior.",
    )

    # Una categoría desconocida debe usar la imagen genérica
    inventario.agregar_producto(datos_producto("GEN-0001", "Otros"))
    html_generica = cliente.get("/?q=GEN-0001").get_data(as_text=True)
    verificar(
        "/static/provisionales/generica.svg" in html_generica,
        "Una categoría desconocida no usa la imagen genérica.",
    )


def probar_foto_valida(cliente):
    """Subir una foto válida al crear un producto la guarda con el SKU."""
    datos = datos_producto("FOT-0001")
    datos["foto"] = (io.BytesIO(PNG_VALIDO), "foto.png")
    respuesta = cliente.post(
        "/nuevo", data=datos, content_type="multipart/form-data"
    )
    verificar(
        respuesta.status_code == 302,
        f"Se esperaba una redirección y se obtuvo {respuesta.status_code}.",
    )

    producto = inventario.obtener_producto_por_sku("FOT-0001")
    verificar(producto is not None, "El producto con foto no se creó.")
    verificar(
        producto["imagen"] == "FOT-0001.png",
        f"La columna imagen guardó '{producto['imagen']}' en vez de 'FOT-0001.png'.",
    )
    verificar(
        (web.FOTOS_DIR / "FOT-0001.png").exists(),
        "El archivo de la foto no se guardó en la carpeta de fotos.",
    )

    detalle = cliente.get("/producto/FOT-0001").get_data(as_text=True)
    verificar(
        "/static/fotos/FOT-0001.png" in detalle,
        "El detalle no muestra la foto subida.",
    )


def probar_archivo_no_imagen(cliente):
    """Un archivo que no es imagen debe rechazarse con un mensaje claro."""
    datos = datos_producto("FOT-0002")
    datos["foto"] = (io.BytesIO(b"esto es texto"), "nota.txt")
    respuesta = cliente.post(
        "/nuevo", data=datos, content_type="multipart/form-data"
    )
    html = respuesta.get_data(as_text=True)
    verificar(respuesta.status_code == 200, "El formulario no volvió a mostrarse.")
    verificar(
        "JPG, PNG o WEBP" in html,
        "No se muestra el mensaje de formatos permitidos.",
    )
    verificar(
        inventario.obtener_producto_por_sku("FOT-0002") is None,
        "Se creó el producto aunque el archivo no era una imagen.",
    )


def probar_archivo_falso(cliente):
    """Un archivo con extensión .png pero contenido falso debe rechazarse."""
    datos = datos_producto("FOT-0003")
    datos["foto"] = (io.BytesIO(b"no soy una imagen"), "falsa.png")
    respuesta = cliente.post(
        "/nuevo", data=datos, content_type="multipart/form-data"
    )
    html = respuesta.get_data(as_text=True)
    verificar(
        "no parece una imagen" in html,
        "No se muestra el mensaje de imagen no válida.",
    )
    verificar(
        inventario.obtener_producto_por_sku("FOT-0003") is None,
        "Se creó el producto con un archivo falso.",
    )


def probar_foto_muy_grande(cliente):
    """Una foto de más de 2 MB debe rechazarse."""
    datos = datos_producto("FOT-0004")
    grande = b"\x89PNG\r\n\x1a\n" + b"0" * (2 * 1024 * 1024)
    datos["foto"] = (io.BytesIO(grande), "grande.png")
    respuesta = cliente.post(
        "/nuevo", data=datos, content_type="multipart/form-data"
    )
    html = respuesta.get_data(as_text=True)
    verificar(
        "2 MB" in html,
        "No se muestra el mensaje del tamaño máximo de 2 MB.",
    )
    verificar(
        inventario.obtener_producto_por_sku("FOT-0004") is None,
        "Se creó el producto con una foto demasiado grande.",
    )


def probar_peticion_demasiado_grande(cliente):
    """Una subida que supera el límite de la petición también se rechaza."""
    datos = datos_producto("FOT-0005")
    enorme = b"\x89PNG\r\n\x1a\n" + b"0" * (4 * 1024 * 1024)
    datos["foto"] = (io.BytesIO(enorme), "enorme.png")
    respuesta = cliente.post(
        "/nuevo",
        data=datos,
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    html = respuesta.get_data(as_text=True)
    verificar(
        respuesta.status_code == 200 and "2 MB" in html,
        "No se muestra el mensaje al superar el límite de la petición.",
    )
    verificar(
        inventario.obtener_producto_por_sku("FOT-0005") is None,
        "Se creó el producto con una petición demasiado grande.",
    )


def probar_cambiar_foto(cliente):
    """El detalle permite cambiar la foto y borra el archivo anterior."""
    respuesta = cliente.post(
        "/producto/ESC-0001/foto",
        data={"foto": (io.BytesIO(PNG_VALIDO), "nueva.png")},
        content_type="multipart/form-data",
    )
    verificar(respuesta.status_code == 302, "No se redirigió tras cambiar la foto.")

    producto = inventario.obtener_producto_por_sku("ESC-0001")
    verificar(
        producto["imagen"] == "ESC-0001.png",
        "La foto nueva no quedó guardada en la base.",
    )
    verificar(
        (web.FOTOS_DIR / "ESC-0001.png").exists(),
        "No se guardó el archivo de la foto nueva.",
    )

    # Reemplazar por JPG debe borrar el PNG anterior
    respuesta = cliente.post(
        "/producto/ESC-0001/foto",
        data={"foto": (io.BytesIO(JPG_VALIDO), "otra.jpg")},
        content_type="multipart/form-data",
    )
    verificar(respuesta.status_code == 302, "No se redirigió al reemplazar la foto.")

    producto = inventario.obtener_producto_por_sku("ESC-0001")
    verificar(
        producto["imagen"] == "ESC-0001.jpg",
        "La segunda foto no actualizó la columna imagen.",
    )
    verificar(
        (web.FOTOS_DIR / "ESC-0001.jpg").exists(),
        "No se guardó el archivo JPG nuevo.",
    )
    verificar(
        not (web.FOTOS_DIR / "ESC-0001.png").exists(),
        "No se borró el archivo PNG anterior.",
    )


PRUEBAS = [
    ("Imagen provisional por categoría", probar_provisional),
    ("Subir foto válida al crear producto", probar_foto_valida),
    ("Rechazar archivo que no es imagen", probar_archivo_no_imagen),
    ("Rechazar imagen con contenido falso", probar_archivo_falso),
    ("Rechazar foto de más de 2 MB", probar_foto_muy_grande),
    ("Rechazar petición que supera el límite", probar_peticion_demasiado_grande),
    ("Cambiar foto desde el detalle", probar_cambiar_foto),
]


def main():
    with tempfile.TemporaryDirectory() as directorio:
        cliente = preparar_cliente(directorio)

        exitosas = 0
        for nombre, prueba in PRUEBAS:
            try:
                prueba(cliente)
                print(f"[PASÓ] {nombre}")
                exitosas += 1
            except Exception as error:
                print(f"[FALLÓ] {nombre}: {error}")

    print(f"\nResultado: {exitosas} de {len(PRUEBAS)} pruebas pasaron.")
    print("La base de datos real y la carpeta de fotos no fueron modificadas.")


if __name__ == "__main__":
    main()
