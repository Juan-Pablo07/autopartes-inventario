# AGENTS.md

Reglas de trabajo para este repositorio.

## 1. Descripción del proyecto

Demo de un sistema de inventario para una tienda de autopartes.

- Cada pieza tiene un código único (**SKU**) y un **código de barras Code 128** generado a partir del SKU.
- Se pueden imprimir **etiquetas** (6 x 4 cm) con nombre, SKU, precio de venta, código de barras y el logo pequeño.
- El sistema registra **entradas y salidas de stock**.
- Cada producto puede tener una **foto**; si no la tiene, se muestra una imagen provisional según su categoría.
- El nombre de la tienda se define en la constante `NOMBRE_TIENDA` de `app/web.py`.

## 2. Stack

- **Python**
- **SQLite** (base de datos local)
- **Flask** con plantillas HTML y un solo CSS (`app/static/estilo.css`)
- **python-barcode** (códigos de barras Code 128 en SVG, generados en memoria)
- **SVG** para el logo (`app/static/logo.svg`) y las imágenes provisionales (`app/static/provisionales/`)

## 3. Reglas de trabajo

- Avanzar **paso a paso** y hacer **solo lo que se pide** en cada prompt, sin agregar extras.
- Al terminar cada paso, explicar en **español sencillo** qué se creó y cómo ejecutarlo.
- Código **simple y legible**, con **comentarios breves en español**.
- **Nunca** borrar ni sobrescribir la base de datos existente sin pedir confirmación. Antes de migrar su esquema, crear un respaldo en `data/` y pedir confirmación.
- Todo **SKU debe ser único**; validar siempre antes de insertar.
- Los códigos de barras se generan en memoria (sin guardar archivos) y sin servicios externos.
- Las fotos de productos se guardan en **`app/static/fotos/`** con el nombre del SKU (por ejemplo `ESC-0001.jpg`). Formatos permitidos: JPG, PNG o WEBP, máximo 2 MB.
- Las imágenes provisionales viven en **`app/static/provisionales/`** y se eligen por categoría (Escape, Carrocería, Aros y llantas, Interior, Accesorios y una genérica).
- Para cambiar el nombre de la tienda, editar solo `NOMBRE_TIENDA` en `app/web.py`.

## 4. Estructura de carpetas

```
Autopartes/
├── app/              # Código de la aplicación
├── data/             # Base de datos SQLite y respaldos
├── README.md         # Documentación del proyecto
└── requirements.txt  # Dependencias de Python
```

Dentro de `app/`:

- `templates/`: plantillas HTML.
- `static/estilo.css`: único CSS.
- `static/logo.svg`: logo de la tienda.
- `static/fotos/`: fotos subidas de los productos.
- `static/provisionales/`: imágenes SVG por categoría cuando no hay foto.

## 5. Convenciones

- Nombres de archivos y variables en **minúsculas con guiones bajos** (ejemplo: `registrar_entrada.py`, `codigo_sku`).
- Los textos de la **interfaz en español**.
- La columna `imagen` de `productos` guarda solo el nombre del archivo de la foto; la columna puede quedar vacía.

## 6. Cómo ejecutar el proyecto

```bash
# 1. Instalar dependencias
pip install -r requirements.txt

# 2. Crear la base de datos (solo la primera vez)
python app/init_db.py

# 3. Cargar datos de ejemplo (opcional)
python app/datos_ejemplo.py

# 4. Levantar la interfaz web
python app/web.py
```

Abrir <http://127.0.0.1:5000> en el navegador.

Si la base ya existía antes de la columna `imagen`, migrarla con:

```bash
python app/migrar_db.py
```

El script crea un respaldo en `data/` y pide confirmación antes de modificar.

Rutas principales: inventario (`/`), detalle (`/producto/<sku>`), cambiar foto
(`POST /producto/<sku>/foto`), nuevo producto (`/nuevo`), stock bajo
(`/stock-bajo`), escaneo (`/escanear`), código de barras (`/barcode/<sku>.svg`),
etiqueta individual (`/etiqueta/<sku>`) y etiquetas de todos los productos
(`/etiquetas`).

Pruebas (usan una copia temporal de la base y una carpeta temporal de fotos):

```bash
python app/probar_inventario.py
python app/probar_web.py
```
