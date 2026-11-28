# Cómo está hecho

Las decisiones que no se deducen leyendo el código.

## La API

| Método | Ruta | Qué hace |
|---|---|---|
| `GET` | `/health` | Chequeo de vida (siempre abierto) |
| `POST` | `/auth/google` | Canjea el ID token de Google por una sesión propia (abierto, con límite de fallos) |
| `POST` | `/api/scan-label` | Sube una imagen y devuelve lo que Gemini pudo leer |
| `GET` | `/api/wines` | Lista el inventario; `foto_url` viene sin firmar |
| `GET` | `/api/wines/{codigo}` | Un vino, con su `foto_url` ya firmada |
| `POST` | `/api/wines` | Crea un vino y le asigna código |
| `PUT` | `/api/wines/{codigo}` | Edita sus datos; el código no cambia |
| `DELETE` | `/api/wines/{codigo}` | Lo saca del inventario; las catas quedan |
| `PATCH` | `/api/wines/{codigo}/stock` | Corrige el stock (`delta`) sin registrar cata |
| `POST` | `/api/wines/{codigo}/foto` | Sube la etiqueta al bucket |
| `POST` | `/api/wines/{codigo}/consume` | Descuenta una botella y registra la cata |
| `GET` | `/api/catas` | El histórico completo |
| `GET` | `/api/wines/{codigo}/catas` | Las catas de un vino |
| `GET` | `/api/pendientes` | Los vinos que no están en la cava, comprados incluidos |
| `POST` | `/api/pendientes` | Anota uno; solo el nombre es obligatorio |
| `PUT` | `/api/pendientes/{id}` | Edita sus datos |
| `DELETE` | `/api/pendientes/{id}` | Lo borra, con su foto |
| `POST` | `/api/pendientes/{id}/foto` | Sube la etiqueta al bucket |
| `POST` | `/api/pendientes/{id}/comprado` | Lo cuelga del vino de la cava en que terminó |

Todo lo de `/api` pide credencial: la sesión en `Authorization: Bearer`, o
la clave compartida en `X-App-Token` mientras `APP_TOKEN` siga definida.

### Entrar con Google

El ID token de Google dura una hora, así que se canjea una sola vez por una
sesión propia de 30 días (`backend/app/sesion.py`): un HMAC con
`SESSION_SECRET` sobre el email y el vencimiento, sin base de datos.

- **No hay logout del lado del servidor.** Para cortar el acceso de alguien se
  lo saca de `ALLOWED_EMAILS`, que se vuelve a mirar en cada pedido. Para
  cerrar todas las sesiones, se rota el secreto.
- **No va en cookie.** El frontend (Pages) y la API (Cloud Run) son orígenes
  distintos, y Safari bloquea las cookies de terceros.
- **El botón es Google Identity Services**, que en Chrome usa FedCM. Su script
  y su iframe están habilitados en la CSP solo si hay `VITE_GOOGLE_CLIENT_ID`.

Una botella se carga en dos pasos: primero se crea el vino (JSON) y después se
le sube la foto. Así el escaneo que alguien abandona no deja fotos huérfanas.

Descorchar y ajustar el stock son cosas distintas a propósito: `consume` baja
una botella **y** escribe la cata; `stock` solo corrige el inventario. Confundir
las dos arruina el histórico.

Por eso tomar una botella sin ganas de puntuarla también va por `consume`, con
la puntuación vacía: queda en el histórico que se tomó ese día, sin copas, y el
promedio del vino no la cuenta.


**Las fotos nunca se sirven públicamente.** El bucket tiene
`public-access-prevention` activo. En la columna `foto_url` del Sheet se guarda
el nombre del objeto, no una URL, y las URLs de lectura se firman on demand y
caducan a la hora. `foto_url` tampoco se acepta en `POST /api/wines`: solo lo
escribe el endpoint de foto, para que un cliente no pueda apuntarlo a una URL
arbitraria.

**Las credenciales no viajan en la imagen.** `.dockerignore` deja afuera `.env`
y `credentials.json`; en Cloud Run se inyectan desde Secret Manager, el JSON
montado como archivo y la API key como variable de entorno.

**La fecha de ingreso la pone el servidor; la de consumo, quien anota.**
`fecha_ingreso` se genera server-side y nunca se acepta del cliente. La cata,
en cambio, se anota cuando uno se acuerda: descorchar, anotar y editar aceptan
un `fecha_consumo` opcional (sin futuro). Si no viene, es "ahora", y al editar
queda la que estaba.

**Las imágenes se validan de verdad.** No alcanza con el `content_type`
declarado: se abre con Pillow para confirmar que sea una imagen, además del
límite de tamaño.

**La planilla se edita a mano, así que nada confía en ella.** Una fila con datos
inválidos se descarta sin tumbar el listado entero, y en la UI una fecha que no
parsea o una añada menor a 1900 se omiten en vez de mostrarse crudas.

**Los números vienen con el formato puesto.** Una celda con formato de moneda no
llega como `32000` sino como `"$32.000"`, y eso hacía desaparecer el vino entero
del listado. `parse_sheet_number` los normaliza, distinguiendo el punto de miles
del decimal: en `"32.000"` el punto agrupa, en `"32.5"` separa decimales.

**Un vino sin etiqueta se carga igual.** Una caja comprada al productor no
dice región ni graduación, así que las dos son opcionales en la API. Lo que
sigue siendo obligatorio es lo que arma el código (bodega, varietal, añada) y un
nombre para mostrarlo. La pantalla de carga las sigue pidiendo cuando hay
etiqueta, porque ahí están escritas. `distintivo` es cómo se reconoce la botella
en el estante: lo que se le escribió con fibra, una cinta. Sirve para cualquier
vino, pero sin etiqueta es lo único que la separa de la de al lado.

**La graduación se guarda como número.** Se acepta la coma al escribirla, porque
es como se teclea en es-AR, pero se guarda con punto y sin el símbolo: `13.5`.
La app le pone la coma y el `%` al mostrarla. Dos grafías del mismo dato no se
ordenan ni se comparan.

**El `codigo_vino` es inmutable.** No se regenera al editar, aunque cambien la
bodega, el varietal o la añada: es la clave que usan las catas, el objeto en el
bucket y las rutas HTTP. Es un identificador, no un dato de negocio.

**Borrar un vino conserva sus catas.** El histórico es la única memoria de que
esas botellas se tomaron; las huérfanas se muestran con el código crudo.

**Un pendiente no es un vino con stock 0.** Lo que se probó en una cena o
alguien recomendó vive en su propia pestaña: casi nunca se sabe la añada o el
varietal, así que no hay de dónde armar un código, y "se me acabó" no es lo
mismo que "nunca lo tuve". Con puntuación se probó; sin ella, las notas son lo
que contó quien lo recomendó.

**Comprarlo pasa por la carga de siempre.** "Lo compré" abre la pantalla de
nueva botella con los datos puestos, para no duplicar el alta ni el aviso de
que ya está en la cava. Arranca por la foto, porque la botella ya está en la
mano: la etiqueta completa lo que el pendiente no sabía, y lo que no lee queda
como estaba anotado. Recién con el vino creado (o con stock sumado), el
pendiente se cuelga de él por uuid: si se había probado, esa cata pasa al
histórico con el día de la cena, y si tenía foto y el vino no, GCS la copia
adentro del bucket. Marcarlo dos veces no escribe nada la segunda.

## Código de vino

Cada botella tiene un UUID técnico (`id`) y un código legible que es el que se
usa en la API:

```
TRA-MAL-2020-0001
 │   │    │    └── contador dentro de la combinación
 │   │    └─────── añada
 │   └──────────── 3 letras del varietal
 └──────────────── 3 letras de la bodega
```
