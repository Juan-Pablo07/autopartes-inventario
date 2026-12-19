# Autopartes

Demo de un sistema de inventario para una tienda de autopartes, hecho con
Python, SQLite, Flask y python-barcode.

Cada pieza tiene un **SKU único** y un **código de barras Code 128** generado a
partir de ese SKU. El sistema registra **entradas y salidas de stock**, y la
interfaz web permite consultar el inventario, ver el detalle de cada producto,
agregar productos con foto, revisar el stock bajo y **escanear o imprimir
etiquetas**.

## Capturas

![Inventario con alertas de stock bajo](docs/capturas/inventario.png)

![Detalle del producto con código de barras](docs/capturas/detalle.png)

![Etiqueta imprimible de 6 x 4 cm](docs/capturas/etiqueta.png)

## Demo rápida

Para correr la demo desde cero (por ejemplo, después de clonar el repositorio):

```bash
# 1. Clonar el repositorio
git clone https://github.com/Juan-Pablo07/autopartes-inventario.git
cd autopartes-inventario

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Crear la base de datos
python app/init_db.py

# 4. Cargar los datos de ejemplo
python app/datos_ejemplo.py

# 5. Levantar la interfaz web
python app/web.py
```

Abrir <http://127.0.0.1:5000> en el navegador.

> **Nota:** la base de datos (`data/*.db`) y las fotos subidas por usuarios
> (`app/static/fotos/`) **no se incluyen** en el repositorio. La base se crea
> con `init_db.py` y las fotos se van guardando al usar la aplicación. Las
> imágenes provisionales, el logo y el resto del código sí están incluidos.

## Estructura

```
Autopartes/
├── app/
│   ├── database.py          # Conexión, tablas y migración de la columna imagen
│   ├── init_db.py           # Crea la base de datos desde cero
│   ├── migrar_db.py         # Agrega la columna imagen a bases anteriores
│   ├── datos_ejemplo.py     # Carga 7 productos de ejemplo
│   ├── inventario.py        # Lógica del inventario
│   ├── probar_inventario.py # Pruebas sobre una copia temporal
│   ├── probar_web.py        # Pruebas de fotos con el cliente de Flask
│   ├── web.py               # Servidor Flask, nombre de la tienda y fotos
│   ├── templates/           # Plantillas HTML (incluye etiqueta y etiquetas)
│   └── static/
│       ├── estilo.css       # Estilos de la interfaz y de impresión
│       ├── logo.svg         # Ícono del logo (rin estilizado)
│       ├── fotos/           # Fotos subidas: SKU.jpg, SKU.png o SKU.webp
│       └── provisionales/   # Imágenes SVG por categoría cuando no hay foto
├── data/
│   ├── autopartes.db                         # Base de datos SQLite
│   ├── autopartes_respaldo.db                # Respaldo anterior
│   └── autopartes_antes_de_imagen_*.db       # Respaldos previos a la columna imagen
├── AGENTS.md
├── README.md
└── requirements.txt
```

## Logo y nombre de la tienda

- El logo es `app/static/logo.svg`: un rin estilizado en blanco sobre el verde
  oscuro del menú (`#115e59`). Se muestra en la cabecera, como favicon de la
  pestaña y pequeño en una esquina de las etiquetas imprimibles.
- El nombre visible de la tienda se define en **un solo lugar**:
  `NOMBRE_TIENDA = "Autopartes"` al inicio de `app/web.py`. Si lo cambias, se
  actualiza en la cabecera, los títulos de las páginas, el pie y las etiquetas.
  Reinicia el servidor después de cambiarlo.

## Fotos de productos

- La tabla `productos` tiene la columna `imagen` (texto, puede estar vacía).
  Guarda solo el nombre del archivo; las fotos viven en
  `app/static/fotos/` con el nombre del SKU (por ejemplo `ESC-0001.jpg`).
- En **Nuevo producto** hay un campo opcional de foto: acepta JPG, PNG o WEBP
  de hasta 2 MB. El tipo y el tamaño se validan con mensajes en español.
- En el **detalle** del producto se muestra la foto en grande y hay un
  formulario **Cambiar foto** para reemplazarla. La imagen anterior se borra.
- En el **inventario** y en **Stock bajo** se muestra una miniatura cuadrada de
  48 px junto al nombre.
- Si un producto no tiene foto, se muestra una imagen provisional según su
  categoría desde `app/static/provisionales/`:
  Escape, Carrocería, Aros y llantas, Interior, Accesorios y una genérica para
  cualquier otra categoría.
- Los productos de ejemplo no tienen foto, por lo que usan su imagen provisional.

## Páginas y rutas

- **Inventario** (`/`): campo **Escanear código** (con el cursor enfocado), tres
  tarjetas de resumen (productos, unidades en stock y productos con stock bajo),
  buscador y tabla de productos con miniatura, resaltado y píldora naranja de
  stock bajo.
- **Detalle de producto** (`/producto/<sku>`): foto grande, formulario para
  cambiarla, datos completos, código de barras, botón **Imprimir etiqueta**,
  historial de movimientos y formularios de entrada y salida.
- **Cambiar foto** (`POST /producto/<sku>/foto`): sube o reemplaza la foto.
- **Nuevo producto** (`/nuevo`): alta de un producto con todos sus campos y foto
  opcional.
- **Stock bajo** (`/stock-bajo`): productos que necesitan reposición, con su
  miniatura.
- **Escanear** (`/escanear?codigo=<sku>`): busca el SKU exacto y abre su detalle;
  si no existe muestra **"Código no encontrado"**.
- **Código de barras** (`/barcode/<sku>.svg`): devuelve el código Code 128 en
  SVG generado en memoria (404 si el SKU no existe).
- **Etiqueta individual** (`/etiqueta/<sku>`): etiqueta de 6 x 4 cm con nombre,
  SKU, precio de venta, código de barras y el logo pequeño, lista para imprimir
  (solo se imprime la etiqueta, sin menú ni botones).
- **Etiquetas** (`/etiquetas`): todas las etiquetas en cuadrícula para imprimir
  en hojas; también está en el menú como **Imprimir etiquetas**.

Los lectores de código de barras funcionan como teclado: escriben el SKU y
presionan Enter. El campo **Escanear código** del inicio los envía directo al
detalle del producto.

## Cómo ejecutar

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

Si ya tienes una base de datos creada antes de la columna `imagen`, ejecuta:

```bash
python app/migrar_db.py
```

El script crea un respaldo en `data/` y pide confirmación antes de agregar la
columna; no borra productos ni movimientos.

## Pruebas

```bash
python app/probar_inventario.py
python app/probar_web.py
```

- `probar_inventario.py` prueba las funciones de inventario (SKU único, precios,
  entradas, salidas, stock bajo y movimientos).
- `probar_web.py` usa el cliente de Flask para probar la foto provisional, subir
  una foto válida, rechazar archivos que no son imagen, rechazar fotos de más de
  2 MB y cambiar la foto desde el detalle.

Ambas pruebas trabajan sobre una copia temporal de la base de datos y no
modifican los datos reales ni la carpeta `app/static/fotos/`.

## Notas

- Si `data/autopartes.db` ya existe, `init_db.py` pide confirmación antes de
  reemplazarla.
- Antes de cualquier migración de esquema se guarda un respaldo en `data/` y se
  pide confirmación.
- Las funciones de `inventario.py` validan SKU único, precios y stock, y
  registran cada movimiento en una sola transacción.
- Las fotos y los códigos de barras funcionan sin internet ni servicios
  externos.
