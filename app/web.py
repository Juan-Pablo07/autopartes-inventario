"""Servidor web del inventario de autopartes.

Uso:
    python app/web.py

Luego abrir http://127.0.0.1:5000
"""

import os
import re
import unicodedata
from io import BytesIO
from pathlib import Path

import barcode
from barcode.writer import SVGWriter
from flask import Flask, Response, flash, redirect, render_template, request, url_for

import inventario

app = Flask(__name__)

# Nombre de la tienda: cámbialo aquí y se actualiza en toda la interfaz
NOMBRE_TIENDA = "Autopartes"

# Clave necesaria para los mensajes flash de la demo
app.secret_key = "demo-inventario-autopartes"

# Carpetas de imágenes dentro de app/static
CARPETA_ESTATICOS = Path(__file__).resolve().parent / "static"
FOTOS_DIR = CARPETA_ESTATICOS / "fotos"

# Formatos y tamaño máximo permitidos para las fotos
EXTENSIONES_FOTO = {"jpg", "jpeg", "png", "webp"}
TAMANO_MAXIMO_FOTO = 2 * 1024 * 1024  # 2 MB
app.config["MAX_CONTENT_LENGTH"] = TAMANO_MAXIMO_FOTO + 1024 * 1024

# Imagen provisional según la categoría (claves sin acentos y en minúsculas)
PROVISIONALES = {
    "escape": "escape.svg",
    "carroceria": "carroceria.svg",
    "aros y llantas": "aros_llantas.svg",
    "interior": "interior.svg",
    "accesorios": "accesorios.svg",
}
PROVISIONAL_GENERICA = "generica.svg"

# Categorías sugeridas en el formulario de nuevo producto
CATEGORIAS = [
    "Escape",
    "Carrocería",
    "Aros y llantas",
    "Interior",
    "Accesorios",
]

# Campos de texto del formulario de nuevo producto
CAMPOS_TEXTO = (
    "sku",
    "nombre",
    "descripcion",
    "categoria",
    "marca",
    "compatibilidad",
)


@app.template_filter("moneda")
def formato_moneda(valor):
    """Muestra los precios con signo de pesos y dos decimales."""
    return f"${valor:,.2f}"


@app.context_processor
def datos_de_la_tienda():
    """Deja el nombre de la tienda disponible en todas las plantillas."""
    return {"nombre_tienda": NOMBRE_TIENDA}


def _sin_acentos(texto):
    """Convierte un texto a minúsculas y sin acentos."""
    normalizado = unicodedata.normalize("NFKD", str(texto or ""))
    return normalizado.encode("ascii", "ignore").decode("ascii").lower().strip()


def _clave_categoria(categoria):
    """Normaliza la categoría para buscar su imagen provisional."""
    return " ".join(_sin_acentos(categoria).split())


@app.template_global()
def foto_producto(producto):
    """Devuelve la URL de la foto real o de la imagen provisional."""
    imagen = (producto.get("imagen") or "").strip()
    if imagen:
        # Se usa solo el nombre del archivo para evitar rutas externas
        nombre = Path(imagen).name
        if (FOTOS_DIR / nombre).exists():
            return url_for("static", filename=f"fotos/{nombre}")

    archivo = PROVISIONALES.get(_clave_categoria(producto.get("categoria")))
    return url_for("static", filename=f"provisionales/{archivo or PROVISIONAL_GENERICA}")


def _es_imagen(cabecera):
    """Comprueba la firma real de los formatos JPG, PNG y WEBP."""
    return (
        cabecera.startswith(b"\xff\xd8\xff")
        or cabecera.startswith(b"\x89PNG\r\n\x1a\n")
        or (cabecera[:4] == b"RIFF" and cabecera[8:12] == b"WEBP")
    )


def _validar_foto(archivo):
    """Valida tipo y tamaño de la foto. Devuelve la extensión o None."""
    if archivo is None or not archivo.filename:
        return None

    extension = Path(archivo.filename).suffix.lower().lstrip(".")
    if extension not in EXTENSIONES_FOTO:
        raise ValueError("La foto debe ser un archivo JPG, PNG o WEBP.")

    # Medir el archivo sin cargarlo completo en memoria
    archivo.stream.seek(0, os.SEEK_END)
    tamano = archivo.stream.tell()
    archivo.stream.seek(0)

    if tamano == 0:
        raise ValueError("La foto está vacía.")
    if tamano > TAMANO_MAXIMO_FOTO:
        raise ValueError("La foto no puede superar los 2 MB.")

    cabecera = archivo.stream.read(12)
    archivo.stream.seek(0)
    if not _es_imagen(cabecera):
        raise ValueError("El archivo no parece una imagen válida (JPG, PNG o WEBP).")

    return "jpg" if extension == "jpeg" else extension


def _nombre_archivo_sku(sku):
    """Convierte el SKU en un nombre de archivo seguro."""
    limpio = re.sub(r"[^A-Za-z0-9_-]", "_", str(sku).strip().upper())
    return limpio or "producto"


def _guardar_foto(archivo, sku, extension):
    """Guarda la foto como SKU.extension y devuelve el nombre del archivo."""
    FOTOS_DIR.mkdir(parents=True, exist_ok=True)
    nombre = f"{_nombre_archivo_sku(sku)}.{extension}"
    archivo.save(FOTOS_DIR / nombre)
    return nombre


def _borrar_foto(nombre):
    """Elimina una foto anterior si existe."""
    if not nombre:
        return
    ruta = FOTOS_DIR / Path(nombre).name
    if ruta.exists():
        ruta.unlink()


def _leer_numero(campo, tipo):
    """Lee un campo numérico del formulario; vacío cuenta como 0."""
    valor = request.form.get(campo, "").strip()
    if valor == "":
        return 0
    return tipo(valor)


@app.errorhandler(413)
def foto_demasiado_grande(error):
    """Responde con un mensaje claro si la petición supera el límite."""
    flash("La foto no puede superar los 2 MB.", "error")
    return redirect(request.referrer or url_for("inicio"))


def generar_codigo_barras(sku):
    """Genera en memoria el código de barras Code 128 del SKU (SVG en bytes)."""
    buffer = BytesIO()
    codigo = barcode.get("code128", sku, writer=SVGWriter())
    codigo.write(
        buffer,
        options={
            "write_text": False,   # El SKU se muestra aparte en la etiqueta
            "module_width": 0.22,
            "module_height": 12.0,
            "quiet_zone": 2.0,
            "margin_top": 0.0,
            "margin_bottom": 0.0,
        },
    )
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Páginas
# ---------------------------------------------------------------------------

@app.route("/")
def inicio():
    """Inventario completo, con búsqueda y tarjetas de resumen."""
    texto = request.args.get("q", "").strip()

    todos = inventario.buscar_productos("")
    productos = inventario.buscar_productos(texto) if texto else todos

    resumen = {
        "total_productos": len(todos),
        "unidades": sum(producto["stock_actual"] for producto in todos),
        "stock_bajo": len(inventario.listar_stock_bajo()),
    }

    return render_template(
        "inicio.html", productos=productos, texto=texto, resumen=resumen
    )


@app.route("/producto/<sku>")
def detalle_producto(sku):
    """Detalle del producto con su historial de movimientos."""
    producto = inventario.obtener_producto_por_sku(sku)
    if producto is None:
        flash(f"No existe un producto con el SKU {sku}.", "error")
        return redirect(url_for("inicio"))

    movimientos = inventario.listar_movimientos(sku)
    return render_template(
        "detalle.html", producto=producto, movimientos=movimientos
    )


@app.post("/producto/<sku>/foto")
def cambiar_foto(sku):
    """Reemplaza la foto del producto desde su página de detalle."""
    producto = inventario.obtener_producto_por_sku(sku)
    if producto is None:
        flash(f"No existe un producto con el SKU {sku}.", "error")
        return redirect(url_for("inicio"))

    try:
        extension = _validar_foto(request.files.get("foto"))
        if extension is None:
            raise ValueError("Selecciona una foto para subir.")
        nombre_nuevo = _guardar_foto(request.files["foto"], producto["sku"], extension)
    except ValueError as error:
        flash(str(error), "error")
    else:
        inventario.actualizar_imagen(producto["sku"], nombre_nuevo)
        if producto["imagen"] and producto["imagen"] != nombre_nuevo:
            _borrar_foto(producto["imagen"])
        flash("Foto actualizada correctamente.", "exito")

    return redirect(url_for("detalle_producto", sku=producto["sku"]))


@app.post("/producto/<sku>/entrada")
def entrada_producto(sku):
    """Registra una entrada de stock desde el detalle del producto."""
    return _registrar_movimiento(sku, inventario.registrar_entrada, "Entrada")


@app.post("/producto/<sku>/salida")
def salida_producto(sku):
    """Registra una salida de stock desde el detalle del producto."""
    return _registrar_movimiento(sku, inventario.registrar_salida, "Salida")


def _registrar_movimiento(sku, funcion, etiqueta):
    """Ejecuta la función de inventario y muestra el resultado con un mensaje."""
    cantidad = request.form.get("cantidad", type=int)
    motivo = request.form.get("motivo", "").strip() or f"{etiqueta} manual"

    try:
        nuevo_stock = funcion(sku, cantidad, motivo)
    except ValueError as error:
        flash(str(error), "error")
    else:
        flash(
            f"{etiqueta} registrada correctamente. Stock actual: {nuevo_stock}.",
            "exito",
        )

    return redirect(url_for("detalle_producto", sku=sku))


@app.route("/nuevo", methods=["GET", "POST"])
def nuevo_producto():
    """Formulario para dar de alta un producto nuevo."""
    if request.method == "POST":
        datos = {
            campo: request.form.get(campo, "").strip() for campo in CAMPOS_TEXTO
        }
        archivo_foto = request.files.get("foto")

        # Validar la foto antes de guardar el producto
        try:
            extension_foto = _validar_foto(archivo_foto)
        except ValueError as error:
            flash(str(error), "error")
            return render_template(
                "nuevo_producto.html",
                valores=request.form,
                categorias=CATEGORIAS,
            )

        try:
            datos["precio_costo"] = _leer_numero("precio_costo", float)
            datos["precio_venta"] = _leer_numero("precio_venta", float)
            datos["stock_actual"] = _leer_numero("stock_actual", int)
            datos["stock_minimo"] = _leer_numero("stock_minimo", int)
        except ValueError:
            flash("Los precios y el stock deben ser números válidos.", "error")
            return render_template(
                "nuevo_producto.html",
                valores=request.form,
                categorias=CATEGORIAS,
            )

        try:
            inventario.agregar_producto(datos)
        except ValueError as error:
            flash(str(error), "error")
            return render_template(
                "nuevo_producto.html",
                valores=request.form,
                categorias=CATEGORIAS,
            )

        sku = datos["sku"].strip().upper()

        # Si se subió una foto, guardarla con el nombre del SKU
        if extension_foto:
            try:
                nombre_foto = _guardar_foto(archivo_foto, sku, extension_foto)
                inventario.actualizar_imagen(sku, nombre_foto)
            except OSError:
                flash(
                    "El producto se guardó, pero no se pudo guardar la foto.",
                    "error",
                )

        flash(f"Producto {sku} agregado correctamente.", "exito")
        return redirect(url_for("detalle_producto", sku=sku))

    return render_template(
        "nuevo_producto.html", valores={}, categorias=CATEGORIAS
    )


@app.route("/stock-bajo")
def stock_bajo():
    """Productos que necesitan reposición."""
    productos = inventario.listar_stock_bajo()
    return render_template("stock_bajo.html", productos=productos)


@app.route("/escanear")
def escanear():
    """Recibe el SKU leído por el lector de código de barras y abre su detalle."""
    codigo = request.args.get("codigo", "").strip()
    if not codigo:
        return redirect(url_for("inicio"))

    producto = inventario.obtener_producto_por_sku(codigo)
    if producto is None:
        flash("Código no encontrado", "error")
        return redirect(url_for("inicio"))

    return redirect(url_for("detalle_producto", sku=producto["sku"]))


@app.route("/barcode/<sku>.svg")
def barcode_svg(sku):
    """Devuelve el código de barras Code 128 del producto como SVG."""
    producto = inventario.obtener_producto_por_sku(sku)
    if producto is None:
        return Response("No existe un producto con ese SKU.", status=404, mimetype="text/plain")

    svg = generar_codigo_barras(producto["sku"])
    return Response(svg, mimetype="image/svg+xml")


@app.route("/etiqueta/<sku>")
def etiqueta(sku):
    """Etiqueta individual del producto, lista para imprimir (6 x 4 cm)."""
    producto = inventario.obtener_producto_por_sku(sku)
    if producto is None:
        flash(f"No existe un producto con el SKU {sku}.", "error")
        return redirect(url_for("inicio"))

    return render_template("etiqueta.html", producto=producto)


@app.route("/etiquetas")
def etiquetas():
    """Etiquetas de todos los productos en cuadrícula para imprimir en hojas."""
    productos = inventario.buscar_productos("")
    return render_template("etiquetas.html", productos=productos)


if __name__ == "__main__":
    app.run(debug=True)
