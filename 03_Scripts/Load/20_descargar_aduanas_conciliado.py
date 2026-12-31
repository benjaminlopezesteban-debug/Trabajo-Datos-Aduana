#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Descarga los archivos comprimidos (.rar, .zip, .7z) de comercio exterior del
Servicio Nacional de Aduanas publicados en datos.gob.cl.

Estructura de destino (bajo 02_Datos/raw/SerNacAduanas/):

    Exportaciones2003-2026/SerNacAdu_Exportaciones<AÑO>/<archivo>
    Importaciones2003-2026/SerNacAdu_Importaciones<AÑO>/<archivo>
    Otros/<archivo>

Nombres: se conserva el nombre original del archivo publicado en el portal.
Si dos recursos distintos caen en la misma ruta, el segundo recibe el sufijo
"__<hash corto de su URL>" para no sobrescribir datos.

Es reanudable: un archivo se omite si ya está completo (coincide con el
manifiesto de descargas previas, con el tamaño declarado por el portal, o, si
el portal no declara tamaño, si tiene firma de archivo comprimido válida).

Uso:
    python3 03_Scripts/Load/20_descargar_aduanas_conciliado.py --help
"""

from __future__ import annotations

import argparse # Parseo de argumentos de línea de comandos
import hashlib # Hash para desambiguar nombres de archivo repetidos
import http.client # Manejo de errores HTTP
import json
import math # Para calcular el tamaño de los archivos y verificar si es finito
import re # Expresiones regulares para parsear el año y limpiar nombres de archivo
import shutil # Para verificar el espacio en disco
import sys # Para imprimir mensajes de error en stderr
import time # Para medir tiempos de espera y marcar el manifiesto con fecha
import urllib.error # Manejo de errores de red y HTTP
import urllib.parse # Parseo de URLs
import urllib.request # Para hacer peticiones HTTP
from collections import Counter # Contar recursos ignorados por formato
from dataclasses import dataclass, field # Para definir la clase Tarea
from pathlib import Path # Import para la manipulacion de rutas de archivos
from typing import Any, Callable # Para tipado de funciones y variables

# ============================================================
# BLOQUE 0 — Configuración
# ============================================================

RAIZ = Path(__file__).resolve().parents[2]
BASE_DATOS = RAIZ / "02_Datos"
DESTINO = BASE_DATOS / "raw" / "SerNacAduanas"
REGISTRO = DESTINO / "_descarga_aduanas.log"
MANIFIESTO = DESTINO / "_manifiesto_aduanas.json"

API = "https://datos.gob.cl/api/3/action/package_search"
ORG = "servicio_nacional_de_aduanas"
FILAS = 100

REINTENTOS = 3
ESPERA_BASE = 5
TIMEOUT_API = 120
TIMEOUT_DESCARGA = 300
USER_AGENT = "descarga-aduanas/1.0"
CHUNK = 1 << 20  # 1 MB
LARGO_MAX_NOMBRE = 150

# Firmas ("magic numbers") de cada formato comprimido soportado.
FIRMAS: dict[str, tuple[bytes, ...]] = {
    "rar": (b"Rar!\x1a\x07",),
    "zip": (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
    "7z": (b"7z\xbc\xaf\x27\x1c",),
}
CATEGORIAS = ("exportaciones", "importaciones", "otros")


# ============================================================
# BLOQUE 1 — Mensajería al usuario
# ============================================================

class Logger:
    def __init__(self, verbose: bool = False, archivo: Path | None = None):
        self.verbose = verbose
        self.archivo = archivo
        self._fh = None

    def abrir(self) -> None:
        if self.archivo is None:
            return
        try:
            self.archivo.parent.mkdir(parents=True, exist_ok=True)
            self._fh = open(self.archivo, "a", encoding="utf-8")
            self._fh.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
            self._fh.flush()
        except OSError as e:
            self._fh = None
            self.aviso(f"No se pudo abrir el registro {self.archivo}: {e}. "
                       f"Se continúa solo con salida por consola.")

    def cerrar(self) -> None:
        if self._fh:
            self._fh.close()
            self._fh = None

    def _emitir(self, nivel: str, msg: str, stream=None) -> None:
        linea = f"[{nivel}] {msg}"
        print(linea, file=stream or sys.stdout, flush=True)
        if self._fh:
            try:
                self._fh.write(linea + "\n")
                self._fh.flush()
            except OSError:
                self._fh = None  # disco lleno o similar: no tumbar la descarga

    def info(self, msg): self._emitir("INFO", msg)
    def ok(self, msg): self._emitir("OK", msg)
    def aviso(self, msg): self._emitir("AVISO", msg)
    def error(self, msg): self._emitir("ERROR", msg, stream=sys.stderr)

    def debug(self, msg):
        if self.verbose:
            self._emitir("DEBUG", msg)


# ============================================================
# BLOQUE 2 — Errores jerárquicos y reintentos
# ============================================================

class ErrorAduanas(Exception):
    reintentable = True


class ErrorRed(ErrorAduanas): ...
class ErrorRespuesta(ErrorAduanas): ...


class ErrorHTTP(ErrorAduanas):
    def __init__(self, codigo: int, motivo: Any):
        super().__init__(f"HTTP {codigo} {motivo}")
        self.codigo = codigo
        # 4xx (salvo timeout/demasiadas peticiones) no mejora reintentando.
        self.reintentable = codigo in (408, 425, 429) or codigo >= 500


class ErrorEstructura(ErrorAduanas):
    reintentable = False


class ErrorVacio(ErrorAduanas):
    reintentable = False


class ErrorDisco(ErrorAduanas):
    reintentable = False


def reintentar(operacion: Callable[[], Any], etiqueta: str, log: Logger) -> Any:
    """Ejecuta `operacion`; reintenta con espera creciente si el error lo permite."""
    for intento in range(1, REINTENTOS + 1):
        try:
            return operacion()
        except ErrorAduanas as e:
            if not e.reintentable or intento == REINTENTOS:
                raise
            espera = ESPERA_BASE * intento
            log.aviso(f"{etiqueta}: intento {intento}/{REINTENTOS} falló "
                      f"({type(e).__name__}: {e}). Reintento en {espera}s…")
            time.sleep(espera)


# ============================================================
# BLOQUE 3 — API y catálogo
# ============================================================

def api_get(url: str, log: Logger) -> dict:
    def una_vez() -> dict:
        pedido = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(pedido, timeout=TIMEOUT_API) as r:
                cuerpo = r.read()
        except urllib.error.HTTPError as e:
            raise ErrorHTTP(e.code, e.reason) from e
        except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
            raise ErrorRed(f"Fallo de red: {e}") from e

        try:
            data = json.loads(cuerpo)
        except ValueError as e:  # JSONDecodeError y UnicodeDecodeError
            raise ErrorRespuesta(f"JSON inválido: {e}") from e

        if not isinstance(data, dict):
            raise ErrorRespuesta("La respuesta JSON no es un objeto")
        if not data.get("success"):
            raise ErrorRespuesta(f"success=false: {data.get('error')!r}")
        if "result" not in data:
            raise ErrorRespuesta("Respuesta sin campo 'result'")
        return data

    return reintentar(una_vez, "API", log)


def catalogo(log: Logger) -> list[dict]:
    """Devuelve los datasets de Aduanas, paginando hasta agotarlos."""
    datasets: list[dict] = []
    ids: set[str] = set()
    inicio = 0
    while True:
        params = urllib.parse.urlencode({
            "fq": f"organization:{ORG}", "rows": FILAS, "start": inicio,
            "sort": "name asc",  # orden estable entre páginas
        })
        url = f"{API}?{params}"
        log.debug(f"GET {url}")
        result = api_get(url, log).get("result")

        if not isinstance(result, dict):
            raise ErrorEstructura("'result' no es un objeto")
        resultados = result.get("results")
        total = result.get("count")
        if not isinstance(total, int):
            raise ErrorEstructura("'result.count' ausente o no numérico")
        if not isinstance(resultados, list):
            raise ErrorEstructura("'result.results' no es lista")
        if not resultados:
            break

        for d in resultados:
            if not isinstance(d, dict):
                continue
            did = str(d.get("id") or id(d))
            if did in ids:
                continue
            ids.add(did)
            datasets.append(d)

        inicio += len(resultados)
        log.debug(f"Catálogo: {inicio}/{total} datasets")
        if inicio >= total:
            break

    if not datasets:
        raise ErrorVacio(f"La organización '{ORG}' no devolvió datasets")
    return datasets


# ============================================================
# BLOQUE 4 — Parseo seguro de tamaños
# ============================================================

def parse_size(valor: Any) -> int | None:
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, str):
        s = valor.strip().replace(",", "")
        if not s:
            return None
        try:
            valor = float(s)
        except ValueError:
            return None
    if isinstance(valor, (int, float)):
        if isinstance(valor, float) and not math.isfinite(valor):
            return None
        return int(valor) if valor > 0 else None
    return None


# ============================================================
# BLOQUE 5 — Clasificación y carpetas (convención del proyecto)
# ============================================================

_RE_ANIO = re.compile(r"(?<!\d)(20\d\d)(?!\d)")


def tipo_y_anio(titulo: str) -> tuple[str | None, str | None]:
    """('Exportaciones'|'Importaciones'|None, 'AAAA'|None) según el título."""
    t = titulo.lower()
    if "xporta" in t:
        tipo = "Exportaciones"
    elif "mporta" in t:
        tipo = "Importaciones"
    else:
        tipo = None
    m = _RE_ANIO.search(titulo)
    return tipo, (m.group(1) if m else None)


def carpeta(titulo: str) -> str:
    """Carpeta relativa a DESTINO:
    <Tipo>2003-2026/SerNacAdu_<Tipo><año>   (o 'Otros' si no se puede clasificar)
    """
    tipo, anio = tipo_y_anio(titulo)
    if not tipo or not anio:
        return "Otros"
    return f"{tipo}2003-2026/SerNacAdu_{tipo}{anio}"


# ============================================================
# BLOQUE 6 — Detección de comprimidos y nombre seguro de archivo
# ============================================================

def extension_comprimida(recurso: dict, permitidas: tuple[str, ...]) -> str | None:
    """Extensión comprimida del recurso (por URL, o por el campo format), o None."""
    url = str(recurso.get("url") or "")
    ext_url = Path(urllib.parse.urlparse(url).path).suffix.lower().lstrip(".")
    if ext_url in permitidas:
        return ext_url
    fmt = str(recurso.get("format") or "").strip().lower().lstrip(".")
    return fmt if fmt in permitidas else None


def nombre_archivo(recurso: dict, ext: str) -> str:
    """Nombre original del archivo (último tramo de la URL), saneado.

    Se decodifica la URL ANTES de tomar el último tramo y se descartan
    separadores, para que algo como '..%2F..%2Fx.rar' no escape de la carpeta.
    """
    ruta = urllib.parse.unquote(urllib.parse.urlparse(recurso["url"]).path)
    base = ruta.replace("\\", "/").rsplit("/", 1)[-1]
    base = re.sub(r'[\x00-\x1f<>:"|?*]+', "_", base).strip(" .")
    if not base:
        base = re.sub(r"[^\w.-]+", "-", str(recurso.get("name") or recurso.get("id") or "recurso"))
        base = base.strip(" .-") or "recurso"
    if not base.lower().endswith(f".{ext}"):
        base = f"{base}.{ext}"
    if len(base) > LARGO_MAX_NOMBRE:
        base = base[: LARGO_MAX_NOMBRE - len(ext) - 1] + f".{ext}"
    return base


def detectar_firma(cabecera: bytes) -> str | None:
    for formato, firmas in FIRMAS.items():
        if any(cabecera.startswith(f) for f in firmas):
            return formato
    return None


# ============================================================
# BLOQUE 7 — Construcción de tareas
# ============================================================

@dataclass(frozen=True)
class Tarea:
    url: str
    destino: Path
    rel: str            # ruta relativa a DESTINO (para logs y manifiesto)
    size: int | None    # tamaño declarado por el portal
    ext: str
    categoria: str      # exportaciones | importaciones | otros
    anio: str | None
    dataset: str


def construir_tareas(datasets: list[dict], formatos: tuple[str, ...],
                     log: Logger) -> list[Tarea]:
    tareas: list[Tarea] = []
    urls_vistas: set[str] = set()
    destinos: dict[Path, str] = {}
    ignorados: Counter = Counter()
    sin_url = url_invalida = duplicados = colisiones = 0

    for p in datasets:
        titulo = str(p.get("title") or "(sin título)")
        tipo, anio = tipo_y_anio(titulo)
        sub = carpeta(titulo)
        categoria = tipo.lower() if (tipo and anio) else "otros"
        avisado_otros = False

        for r in p.get("resources") or []:
            if not isinstance(r, dict):
                continue
            ext = extension_comprimida(r, formatos)
            if ext is None:
                ignorados[str(r.get("format") or "").strip().upper() or "SIN FORMATO"] += 1
                continue

            url = str(r.get("url") or "").strip()
            if not url:
                sin_url += 1
                log.aviso(f"Recurso comprimido sin URL en '{titulo}' → omitido")
                continue
            if urllib.parse.urlparse(url).scheme.lower() not in ("http", "https"):
                url_invalida += 1
                log.aviso(f"URL no http(s) en '{titulo}': {url[:80]} → omitido")
                continue
            if url in urls_vistas:
                duplicados += 1
                log.debug(f"URL repetida en '{titulo}': {url}")
                continue
            urls_vistas.add(url)

            if sub == "Otros" and not avisado_otros:
                avisado_otros = True
                log.aviso(f"Dataset no clasificable por tipo/año: '{titulo}' → Otros")

            destino = DESTINO / sub / nombre_archivo(r, ext)
            if destino in destinos and destinos[destino] != url:
                colisiones += 1
                hash_url = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
                nuevo = destino.with_name(f"{destino.stem}__{hash_url}{destino.suffix}")
                log.aviso(f"Mismo nombre, distinta URL: {destino.name} → {nuevo.name}")
                destino = nuevo
            destinos[destino] = url

            tareas.append(Tarea(
                url=url,
                destino=destino,
                rel=destino.relative_to(DESTINO).as_posix(),
                size=parse_size(r.get("size")),
                ext=ext,
                categoria=categoria,
                anio=anio,
                dataset=titulo,
            ))

    if sin_url:
        log.aviso(f"{sin_url} recursos comprimidos descartados por no tener URL")
    if url_invalida:
        log.aviso(f"{url_invalida} recursos descartados por URL no http(s)")
    if duplicados:
        log.info(f"{duplicados} recursos con URL repetida (se descargan una vez)")
    if colisiones:
        log.info(f"{colisiones} nombres repetidos desambiguados con hash de URL")
    if ignorados:
        detalle = ", ".join(f"{f}: {n}" for f, n in ignorados.most_common())
        log.info(f"Recursos no comprimidos ignorados: {sum(ignorados.values())} ({detalle})")
    if not tareas:
        raise ErrorVacio(
            f"No se encontraron recursos comprimidos ({', '.join(formatos)}) para descargar"
        )
    return tareas


# ============================================================
# BLOQUE 8 — Manifiesto de descargas (para reanudar con tamaños declarados poco fiables)
# ============================================================

class Manifiesto:
    def __init__(self, ruta: Path, log: Logger):
        self.ruta = ruta
        self.log = log
        self.datos: dict[str, dict] = {}

    def cargar(self) -> None:
        if not self.ruta.is_file():
            return
        try:
            contenido = json.loads(self.ruta.read_text(encoding="utf-8"))
            archivos = contenido.get("archivos")
            if not isinstance(archivos, dict):
                raise ValueError("falta 'archivos'")
            self.datos = {k: v for k, v in archivos.items() if isinstance(v, dict)}
        except (OSError, ValueError, AttributeError) as e:
            self.log.aviso(f"Manifiesto ilegible ({e}); se ignora y se reconstruirá.")
            self.datos = {}

    def coincide(self, t: Tarea, real: int) -> bool:
        m = self.datos.get(t.rel)
        return bool(m) and m.get("bytes") == real and m.get("url") == t.url

    def registrar(self, t: Tarea, nbytes: int) -> None:
        self.datos[t.rel] = {
            "url": t.url,
            "bytes": nbytes,
            "fecha": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        self._guardar()

    def _guardar(self) -> None:
        tmp = self.ruta.with_name(self.ruta.name + ".tmp")
        try:
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(
                json.dumps({"version": 1, "archivos": self.datos},
                           ensure_ascii=False, indent=1),
                encoding="utf-8",
            )
            tmp.replace(self.ruta)
        except OSError as e:
            self.log.aviso(f"No se pudo guardar el manifiesto: {e}")


# ============================================================
# BLOQUE 9 — ¿Está completo el archivo local?
# ============================================================

def firma_valida(ruta: Path) -> bool:
    try:
        with open(ruta, "rb") as f:
            return detectar_firma(f.read(8)) is not None
    except OSError:
        return False


def esta_completo(t: Tarea, manifiesto: Manifiesto) -> bool:
    """True si el archivo local se considera completo y no hay que re-descargarlo.

    1. Coincide con lo registrado en una descarga anterior (tamaño real + URL).
    2. Coincide con el tamaño declarado por el portal.
    3. El portal no declara tamaño: se acepta si tiene firma de comprimido válida
       (evita re-descargar GB en cada ejecución).
    """
    if not t.destino.is_file():
        return False
    try:
        real = t.destino.stat().st_size
    except OSError:
        return False
    if real == 0:
        return False
    if manifiesto.coincide(t, real):
        return True
    if t.size is not None:
        return real == t.size
    return firma_valida(t.destino)


# ============================================================
# BLOQUE 10 — Descarga atómica y validada
# ============================================================

def _borrar(ruta: Path) -> None:
    try:
        ruta.unlink(missing_ok=True)
    except OSError:
        pass


def descargar(t: Tarea, log: Logger) -> int:
    """Descarga a .parcial, valida y renombra de forma atómica. Devuelve bytes reales."""
    try:
        t.destino.parent.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise ErrorDisco(f"No se pudo crear {t.destino.parent}: {e}") from e

    parcial = t.destino.with_name(t.destino.name + ".parcial")
    _borrar(parcial)
    pedido = urllib.request.Request(t.url, headers={"User-Agent": USER_AGENT})

    try:
        try:
            resp = urllib.request.urlopen(pedido, timeout=TIMEOUT_DESCARGA)
        except urllib.error.HTTPError as e:
            raise ErrorHTTP(e.code, e.reason) from e
        except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
            raise ErrorRed(f"No se pudo conectar: {e}") from e

        with resp:
            tipo_contenido = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" in tipo_contenido:
                raise ErrorRespuesta(
                    f"El servidor devolvió HTML ({tipo_contenido}) en vez de un comprimido"
                )
            largo = resp.headers.get("Content-Length")

            try:
                salida = open(parcial, "wb")
            except OSError as e:
                raise ErrorDisco(f"No se pudo crear {parcial.name}: {e}") from e
            with salida:
                while True:
                    try:
                        bloque = resp.read(CHUNK)
                    except (OSError, http.client.HTTPException) as e:
                        raise ErrorRed(f"Conexión interrumpida: {e}") from e
                    if not bloque:
                        break
                    try:
                        salida.write(bloque)
                    except OSError as e:
                        raise ErrorDisco(f"Error de escritura: {e}") from e

        real = parcial.stat().st_size
        if real == 0:
            raise ErrorRespuesta("El servidor devolvió un archivo vacío")

        if largo:
            try:
                esperado: int | None = int(largo)
            except ValueError:
                esperado = None
                log.debug(f"Content-Length no numérico: {largo!r}")
            if esperado is not None and real != esperado:
                raise ErrorRespuesta(f"Tamaño descargado ({real}) ≠ Content-Length ({esperado})")
        elif t.size and real != t.size:
            log.aviso(f"{t.rel}: sin Content-Length y tamaño real ({real}) ≠ declarado ({t.size})")

        with open(parcial, "rb") as f:
            detectada = detectar_firma(f.read(8))
        if detectada is None:
            raise ErrorRespuesta("Firma inválida: no es .rar/.zip/.7z (archivo corrupto o no comprimido)")
        if detectada != t.ext:
            log.aviso(f"{t.rel}: se publicó como .{t.ext} pero el contenido es {detectada}")

        try:
            parcial.replace(t.destino)
        except OSError as e:
            raise ErrorDisco(f"No se pudo mover a destino final: {e}") from e
        return real
    except BaseException:
        _borrar(parcial)  # también ante Ctrl+C
        raise


# ============================================================
# BLOQUE 11 — CLI, filtros, plan y ejecución
# ============================================================

def _anio_valido(valor: str) -> str:
    if not re.fullmatch(r"20\d{2}", valor):
        raise argparse.ArgumentTypeError(f"'{valor}' no es un año válido (use 4 dígitos, p. ej. 2024)")
    return valor


def _lista_formatos(valor: str) -> tuple[str, ...]:
    items = [x.strip().lower().lstrip(".") for x in valor.split(",") if x.strip()]
    invalidos = [x for x in items if x not in FIRMAS]
    if not items or invalidos:
        raise argparse.ArgumentTypeError(
            f"formatos no soportados: {invalidos or valor!r}. Válidos: {', '.join(FIRMAS)}"
        )
    return tuple(dict.fromkeys(items))


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="descargar_aduanas_conciliado.py",
        description=("Descarga los archivos comprimidos de comercio exterior del "
                     "Servicio Nacional de Aduanas (datos.gob.cl)."),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Estructura destino (02_Datos/raw/SerNacAduanas/):\n"
            "  Exportaciones2003-2026/SerNacAdu_Exportaciones<AAAA>/\n"
            "  Importaciones2003-2026/SerNacAdu_Importaciones<AAAA>/\n"
            "  Otros/\n\n"
            "Ejemplos:\n"
            "  --dry-run                       plan sin descargar ni crear nada\n"
            "  --solo-anio 2024 -v             solo 2024, con depuración\n"
            "  --tipo exportaciones            solo exportaciones\n"
            "  --formatos rar                  solo .rar (por defecto rar,zip,7z)\n"
            "  --file 2024-03 --file import    por parte del nombre/ruta\n"
            "  --forzar --solo-anio 2024       re-descarga aunque exista\n"
        ),
    )
    p.add_argument("-v", "--verbose", action="store_true", help="Mensajes de depuración")
    p.add_argument("--dry-run", action="store_true",
                   help="Muestra el plan sin descargar ni crear carpetas/log")
    p.add_argument("--forzar", action="store_true", help="Re-descarga aunque el archivo exista")
    p.add_argument("--solo-anio", action="append", default=[], type=_anio_valido,
                   metavar="AAAA", help="Filtra por año. Repetible.")
    p.add_argument("--tipo", action="append", default=[], choices=CATEGORIAS,
                   help="Filtra por categoría. Repetible.")
    p.add_argument("--formatos", type=_lista_formatos, default=tuple(FIRMAS),
                   metavar="LISTA", help="Formatos comprimidos, separados por coma "
                                         f"(por defecto {','.join(FIRMAS)})")
    p.add_argument("--file", action="append", default=[], metavar="PATRON",
                   help="Filtra por substring de la ruta de destino "
                        "(sin distinguir mayúsculas). Repetible.")
    return p.parse_args(argv)


def filtrar_tareas(tareas: list[Tarea], args: argparse.Namespace,
                   log: Logger) -> list[Tarea]:
    resultado = tareas
    if args.solo_anio:
        anios = set(args.solo_anio)
        resultado = [t for t in resultado if t.anio in anios]
        log.info(f"Filtro --solo-anio {sorted(anios)}: {len(resultado)} tareas")
    if args.tipo:
        tipos = set(args.tipo)
        resultado = [t for t in resultado if t.categoria in tipos]
        log.info(f"Filtro --tipo {sorted(tipos)}: {len(resultado)} tareas")
    patrones = [x.lower() for x in args.file if x]
    if patrones:
        resultado = [t for t in resultado if any(x in t.rel.lower() for x in patrones)]
        log.info(f"Filtro --file {patrones}: {len(resultado)} tareas")
    return resultado


def preparar_destino() -> None:
    """Evita crear un árbol en el lugar equivocado y crea el destino."""
    if not BASE_DATOS.is_dir():
        raise ErrorEstructura(
            f"No existe {BASE_DATOS}. Ejecute el script desde 03_Scripts/ del proyecto "
            f"o cree esa carpeta."
        )
    try:
        DESTINO.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise ErrorDisco(f"No se pudo crear {DESTINO}: {e}") from e


def verificar_espacio(pendiente: int, log: Logger) -> None:
    base = DESTINO
    while not base.exists() and base != base.parent:
        base = base.parent
    libre = shutil.disk_usage(base).free
    log.info(f"Espacio libre: {libre / 1e9:.1f} GB | por descargar (declarado): "
             f"{pendiente / 1e9:.2f} GB")
    if pendiente > libre:
        raise ErrorDisco(
            f"Espacio insuficiente: faltan {(pendiente - libre) / 1e9:.2f} GB. "
            f"Libere espacio o use filtros (--solo-anio, --tipo)."
        )


def mostrar_plan(tareas: list[Tarea], manifiesto: Manifiesto, log: Logger) -> None:
    log.info(f"[dry-run] {len(tareas)} tareas planificadas")
    total = sum(t.size for t in tareas if t.size)
    sin_size = sum(1 for t in tareas if t.size is None)
    log.info(f"[dry-run] Tamaño declarado: {total / 1e9:.2f} GB ({sin_size} sin tamaño declarado)")
    for i, t in enumerate(tareas, 1):
        size_txt = f"{t.size / 1e6:.1f} MB" if t.size else "?"
        estado = "ya existe" if esta_completo(t, manifiesto) else "descargar"
        log.info(f"[dry-run] [{i}/{len(tareas)}] {t.rel}  ({size_txt}) → {estado}")


@dataclass
class Resumen:
    bajados: int = 0
    omitidos: int = 0
    fallidos: int = 0
    bytes_bajados: int = 0
    minutos: float = 0.0
    abortado: bool = False
    fallos: list[str] = field(default_factory=list)


def ejecutar(tareas: list[Tarea], forzar: bool, log: Logger,
             manifiesto: Manifiesto, r: Resumen) -> None:
    inicio = time.time()
    total = len(tareas)
    try:
        for i, t in enumerate(tareas, 1):
            if not forzar and esta_completo(t, manifiesto):
                r.omitidos += 1
                log.debug(f"[{i}/{total}] omitido: {t.rel}")
                continue

            try:
                n = reintentar(lambda: descargar(t, log), f"[{i}/{total}] {t.rel}", log)
            except ErrorDisco as e:
                r.fallidos += 1
                r.fallos.append(t.rel)
                r.abortado = True
                log.error(f"[{i}/{total}] FALLÓ {t.rel}: {e}")
                log.error("Error de disco: se detiene la ejecución (lo ya descargado se conserva).")
                break
            except ErrorAduanas as e:
                r.fallidos += 1
                r.fallos.append(t.rel)
                log.error(f"[{i}/{total}] FALLÓ {t.rel}: {type(e).__name__}: {e}")
                continue
            except Exception as e:  # imprevisto: no tumbar una corrida de varios GB
                r.fallidos += 1
                r.fallos.append(t.rel)
                log.error(f"[{i}/{total}] ERROR INESPERADO {t.rel}: {type(e).__name__}: {e}")
                continue

            r.bajados += 1
            r.bytes_bajados += n
            manifiesto.registrar(t, n)
            log.ok(f"[{i}/{total}] {t.rel} ({n / 1e6:.1f} MB)")
    finally:
        r.minutos = (time.time() - inicio) / 60


def imprimir_resumen(r: Resumen, log: Logger) -> None:
    log.info("")
    log.info(f"Descargados: {r.bajados} | omitidos: {r.omitidos} | fallidos: {r.fallidos}")
    log.info(f"{r.bytes_bajados / 1e9:.2f} GB en {r.minutos:.1f} min")
    if r.fallos:
        log.aviso(f"Archivos con fallo ({len(r.fallos)}); vuelva a ejecutar para reintentarlos:")
        for rel in r.fallos:
            log.aviso(f"  - {rel}")
    log.info(f"Registro: {REGISTRO}")


# ============================================================
# BLOQUE 12 — Principal
# ============================================================

def main(argv=None) -> int:
    args = parse_args(argv)
    log = Logger(verbose=args.verbose)

    # 1. Catálogo y tareas
    try:
        log.info("Consultando catálogo de datos.gob.cl…")
        datasets = catalogo(log)
        log.ok(f"{len(datasets)} datasets encontrados")
        log.info(f"Construyendo tareas ({', '.join(args.formatos)})…")
        tareas = construir_tareas(datasets, args.formatos, log)
    except ErrorAduanas as e:
        log.error(f"[{type(e).__name__}] {e}")
        return 1
    except KeyboardInterrupt:
        log.aviso("Interrumpido por el usuario.")
        return 130

    # 2. Filtros
    tareas = filtrar_tareas(tareas, args, log)
    if not tareas:
        log.aviso("Sin tareas tras aplicar filtros. Nada que hacer.")
        return 0

    manifiesto = Manifiesto(MANIFIESTO, log)
    manifiesto.cargar()

    # 3. Dry-run: no toca disco ni abre registro
    if args.dry_run:
        mostrar_plan(tareas, manifiesto, log)
        return 0

    # 4. Destino, registro y ejecución
    try:
        preparar_destino()
    except ErrorAduanas as e:
        log.error(f"[{type(e).__name__}] {e}")
        return 1

    resumen = Resumen()
    interrumpido = False
    log.archivo = REGISTRO
    log.abrir()
    try:
        log.info(f"Destino: {DESTINO}")
        pendientes = [t for t in tareas if args.forzar or not esta_completo(t, manifiesto)]
        log.info(f"Tareas: {len(tareas)} | por descargar: {len(pendientes)}")
        verificar_espacio(sum(t.size or 0 for t in pendientes), log)
        ejecutar(tareas, args.forzar, log, manifiesto, resumen)
    except ErrorAduanas as e:
        log.error(f"[{type(e).__name__}] {e}")
        log.cerrar()
        return 1
    except KeyboardInterrupt:
        interrumpido = True
        log.aviso("Interrumpido por el usuario; los .parcial se eliminaron. "
                  "Puede reanudar volviendo a ejecutar.")
    imprimir_resumen(resumen, log)
    log.cerrar()

    if interrumpido:
        return 130
    return 1 if (resumen.fallidos or resumen.abortado) else 0


if __name__ == "__main__":
    sys.exit(main())
