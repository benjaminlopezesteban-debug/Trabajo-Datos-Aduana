#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Descarga los archivos .rar de comercio exterior del Servicio Nacional de
Aduanas publicados en datos.gob.cl.

Destino:
    ~/Archivo.Personal/03_Proyectos/Actividades_Proyectos/
        Chile-Brasil_LogisticaYComercio/02_Datos/raw/SerNacAduanas/
            ├── Exportaciones/
            ├── Importaciones/
            └── Otros/
                ├── bult/
                ├── docs/
                └── otros/

Nomenclatura:
    <proceso>-<mes>-<año>-<id>.rar
      proceso ∈ {export, import, bult, docs, otros}
      mes     = 2 dígitos ("00" si desconocido)
      año     = 4 dígitos ("0000" si desconocido)
      id      = 8 primeros chars del resource_id, o "sinid<mes><año>"
    Ej: import-04-2024-a1b2c3d4.rar
        import-00-2024-sinid002024.rar

Uso:
    python3 descargar_aduanas.py --help
"""

from __future__ import annotations

import argparse # import que para parsear argumentos de línea de comandos
import json
import re # import para expresiones regulares, se ocupa para parsear el año y mes del título
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# ============================================================
# BLOQUE 0 — Configuración
# ============================================================

HOME = Path.home()
DESTINO = (
    HOME / "Archivo.Personal" / "03_Proyectos" / "Actividades_Proyectos"
    / "Chile-Brasil_LogisticaYComercio" / "02_Datos" / "raw" / "SerNacAduanas"
)
LOG_DIR = (
    HOME / "Archivo.Personal" / "03_Proyectos" / "Actividades_Proyectos"
    / "Chile-Brasil_LogisticaYComercio" / "logs"
)
LOG_FILE = LOG_DIR / "descarga_aduanas.log"

API = "https://datos.gob.cl/api/3/action/package_search"
ORG = "servicio_nacional_de_aduanas"

CATEGORIA_EXPORT = "Exportaciones"
CATEGORIA_IMPORT = "Importaciones"
CATEGORIA_OTROS = "Otros"
CATEGORIAS = (CATEGORIA_EXPORT, CATEGORIA_IMPORT, CATEGORIA_OTROS)

PROCESO_EXPORT = "export"
PROCESO_IMPORT = "import"
PROCESO_BULTOS = "bult"
PROCESO_DOCU = "docs"
PROCESO_OTROS = "otros"
SUBCARPETAS_OTROS = (PROCESO_BULTOS, PROCESO_DOCU, PROCESO_OTROS)

REINTENTOS = 3
ESPERA_BASE = 5
TIMEOUT_API = 120
TIMEOUT_DESCARGA = 300
USER_AGENT = "descarga-aduanas/1.0"
CHUNK = 1 << 20  # 1 MB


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
        self.archivo.parent.mkdir(parents=True, exist_ok=True)
        self._fh = open(self.archivo, "a", encoding="utf-8")
        self._fh.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
        self._fh.flush()

    def cerrar(self) -> None:
        if self._fh:
            self._fh.close()
            self._fh = None

    def _emitir(self, nivel: str, msg: str, stream=None) -> None:
        linea = f"[{nivel}] {msg}"
        print(linea, file=stream or sys.stdout)
        if self._fh:
            self._fh.write(linea + "\n")
            self._fh.flush()

    def info(self, msg): self._emitir("INFO", msg)
    def ok(self, msg): self._emitir("OK", msg)
    def aviso(self, msg): self._emitir("AVISO", msg)
    def error(self, msg): self._emitir("ERROR", msg, stream=sys.stderr)
    def debug(self, msg):
        if self.verbose:
            self._emitir("DEBUG", msg)


# ============================================================
# BLOQUE 2 — Errores jerárquicos + cliente HTTP
# ============================================================

class ErrorAduanas(Exception): ...
class ErrorRed(ErrorAduanas): ...
class ErrorHTTP(ErrorAduanas): ...
class ErrorRespuesta(ErrorAduanas): ...
class ErrorEstructura(ErrorAduanas): ...
class ErrorVacio(ErrorAduanas): ...


def api_get(url: str, log: Logger) -> dict:
    ultimo: ErrorAduanas | None = None
    for intento in range(1, REINTENTOS + 1):
        try:
            pedido = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            try:
                with urllib.request.urlopen(pedido, timeout=TIMEOUT_API) as r:
                    cuerpo = r.read()
            except urllib.error.HTTPError as e:
                raise ErrorHTTP(f"HTTP {e.code} {e.reason}") from e
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                raise ErrorRed(f"Fallo de red: {e}") from e

            try:
                data = json.loads(cuerpo)
            except json.JSONDecodeError as e:
                raise ErrorRespuesta(f"JSON inválido: {e}") from e

            if not isinstance(data, dict):
                raise ErrorRespuesta("La respuesta JSON no es un objeto")
            if not data.get("success"):
                raise ErrorRespuesta(f"success=false: {data.get('error')!r}")
            if "result" not in data:
                raise ErrorRespuesta("Respuesta sin campo 'result'")
            return data

        except (ErrorRed, ErrorHTTP, ErrorRespuesta) as e:
            ultimo = e
            if intento < REINTENTOS:
                espera = ESPERA_BASE * intento
                log.aviso(f"Intento {intento}/{REINTENTOS} falló "
                          f"({type(e).__name__}: {e}). Reintento en {espera}s…")
                time.sleep(espera)

    assert ultimo is not None
    raise ultimo


# ============================================================
# BLOQUE 3 — Catálogo
# ============================================================

def catalogo(log: Logger) -> list[dict]:
    datasets: list[dict] = []
    inicio = 0
    while True:
        params = urllib.parse.urlencode({
            "fq": f"organization:{ORG}", "rows": 100, "start": inicio,
        })
        url = f"{API}?{params}"
        log.debug(f"GET {url}")
        data = api_get(url, log)

        result = data.get("result")
        if not isinstance(result, dict):
            raise ErrorEstructura("'result' no es un objeto")
        resultados = result.get("results")
        total = result.get("count")
        if total is None:
            raise ErrorEstructura("'result.count' ausente")
        if not isinstance(resultados, list):
            raise ErrorEstructura("'result.results' no es lista")
        if not resultados:
            break

        datasets.extend(resultados)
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
    if isinstance(valor, (int, float)):
        return int(valor) if valor > 0 else None
    if isinstance(valor, str):
        s = valor.strip().replace(",", "")
        if not s:
            return None
        try:
            n = float(s)
        except ValueError:
            return None
        return int(n) if n > 0 else None
    return None


# ============================================================
# BLOQUE 5 — Clasificación: categoría, proceso, año, mes
# ============================================================

_PALABRAS_EXPORT = ("exporta", "exportaci")
_PALABRAS_IMPORT = ("importa", "importaci")

_MESES_ES = {
    "enero": "01", "febrero": "02", "marzo": "03", "abril": "04",
    "mayo": "05", "junio": "06", "julio": "07", "agosto": "08",
    "septiembre": "09", "setiembre": "09", "octubre": "10",
    "noviembre": "11", "diciembre": "12",
}


def _detectar_categoria(titulo: str) -> str:
    t = titulo.lower()
    if any(p in t for p in _PALABRAS_EXPORT):
        return CATEGORIA_EXPORT
    if any(p in t for p in _PALABRAS_IMPORT):
        return CATEGORIA_IMPORT
    return CATEGORIA_OTROS


def _detectar_proceso(titulo: str, categoria: str) -> str:
    if categoria == CATEGORIA_EXPORT:
        return PROCESO_EXPORT
    if categoria == CATEGORIA_IMPORT:
        return PROCESO_IMPORT
    t = titulo.lower()
    if "bulto" in t or "bulk" in t:
        return PROCESO_BULTOS
    if "docu" in t or "document" in t:
        return PROCESO_DOCU
    return PROCESO_OTROS


def _detectar_anio_mes(titulo: str) -> tuple[str | None, str | None]:
    anios = re.findall(r"\b(20\d{2})\b", titulo)
    anio = anios[-1] if anios else None
    mes: str | None = None

    if anio:
        m = re.search(rf"{anio}[-/](\d{{1,2}})\b", titulo)
        if m:
            num = int(m.group(1))
            if 1 <= num <= 12:
                mes = f"{num:02d}"
        if not mes:
            tl = titulo.lower()
            for nombre, num in _MESES_ES.items():
                if nombre in tl:
                    mes = num
                    break
    return anio, mes


def clasificar(titulo: str, log: Logger) -> dict:
    """Devuelve dict con: categoria, proceso, anio, mes."""
    categoria = _detectar_categoria(titulo)
    proceso = _detectar_proceso(titulo, categoria)
    anio, mes = _detectar_anio_mes(titulo)

    if anio is None:
        log.aviso(f"Título sin año: '{titulo}' → '{categoria}' sin año")
    if categoria == CATEGORIA_OTROS:
        log.aviso(f"Título no clasificable por tipo: '{titulo}' → Otros")

    return {"categoria": categoria, "proceso": proceso, "anio": anio, "mes": mes}


# ============================================================
# BLOQUE 6 — Nombre seguro del archivo y ruta de destino
# ============================================================

def nombre_archivo(clasif: dict, resource_id: str) -> str:
    """<proceso>-<mes>-<año>-<id>.rar

    Si el recurso no tiene id, el campo id pasa a ser
    'sinid<mes><año>' (ej. 'sinid042024').
    """
    mes = clasif["mes"] or "00"
    anio = clasif["anio"] or "0000"
    rid = (resource_id or "").strip()[:8].lower()
    if not rid:
        rid = f"sinid{mes}{anio}"   
    return f"{clasif['proceso']}-{mes}-{anio}-{rid}.rar"


def ruta_destino(clasif: dict) -> Path:
    """Carpeta destino según categoría y proceso.

    Exportaciones/ e Importaciones/ son planas.
    Otros/ se subdivide por proceso: bult/, docs/, otros/.
    """
    if clasif["categoria"] in (CATEGORIA_EXPORT, CATEGORIA_IMPORT):
        return DESTINO / clasif["categoria"]
    return DESTINO / CATEGORIA_OTROS / clasif["proceso"]


# ============================================================
# BLOQUE 7 — Construcción de tareas
# ============================================================

@dataclass(frozen=True)
class Tarea:
    url: str
    destino: Path
    size: int | None
    resource_id: str
    dataset_titulo: str
    categoria: str
    proceso: str
    anio: str | None
    mes: str | None

    @property
    def relativa(self) -> Path:
        """Ruta relativa a DESTINO para logs y resúmenes."""
        return self.destino.relative_to(DESTINO)


def es_rar(recurso: dict) -> bool:
    fmt = (recurso.get("format") or "").strip().lower()
    if fmt == "rar":
        return True
    url = (recurso.get("url") or "").lower().split("?", 1)[0]
    return url.endswith(".rar")


def construir_tareas(datasets: list[dict], log: Logger) -> list[Tarea]:
    tareas: list[Tarea] = []
    vistos: set[tuple[str, str]] = set()
    sin_url = 0

    for p in datasets:
        titulo = p.get("title") or "(sin título)"
        clasif = clasificar(titulo, log)
        carpeta = ruta_destino(clasif)
        recursos = p.get("resources") or []

        for r in recursos:
            if not es_rar(r):
                continue
            url = r.get("url")
            if not url:
                sin_url += 1
                log.aviso(f"Recurso .rar sin URL en '{titulo}' → omitido")
                continue

            rid = str(r.get("id") or "")
            nombre = nombre_archivo(clasif, rid)
            destino = carpeta / nombre
            clave = (str(destino), url)
            if clave in vistos:
                log.aviso(f"Duplicado: {destino.relative_to(DESTINO)}")
                continue
            vistos.add(clave)

            tareas.append(Tarea(
                url=url,
                destino=destino,
                size=parse_size(r.get("size")),
                resource_id=rid,
                dataset_titulo=titulo,
                categoria=clasif["categoria"],
                proceso=clasif["proceso"],
                anio=clasif["anio"],
                mes=clasif["mes"],
            ))

    if sin_url:
        log.aviso(f"{sin_url} recursos .rar descartados por no tener URL")
    if not tareas:
        raise ErrorVacio("No se encontraron recursos .rar para descargar")
    return tareas


# ============================================================
# BLOQUE 8 — Descarga atómica
# ============================================================

def descargar(tarea: Tarea, log: Logger) -> int:
    """Descarga a .parcial, valida y renombra. Devuelve tamaño real."""
    destino = tarea.destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_suffix(destino.suffix + ".parcial")
    parcial.unlink(missing_ok=True)

    pedido = urllib.request.Request(tarea.url, headers={"User-Agent": USER_AGENT})

    try:
        with urllib.request.urlopen(pedido, timeout=TIMEOUT_DESCARGA) as r:
            content_type = (r.headers.get("Content-Type") or "").lower()
            content_length = r.headers.get("Content-Length")

            if "text/html" in content_type:
                raise ErrorRespuesta(
                    f"El servidor devolvió HTML ({content_type}) en vez de .rar"
                )

            with open(parcial, "wb") as f:
                while True:
                    bloque = r.read(CHUNK)
                    if not bloque:
                        break
                    f.write(bloque)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        parcial.unlink(missing_ok=True)
        raise ErrorRed(f"Fallo durante la descarga: {e}") from e
    except ErrorRespuesta:
        parcial.unlink(missing_ok=True)
        raise

    real = parcial.stat().st_size

    if content_length:
        try:
            esperado = int(content_length)
            if real != esperado:
                parcial.unlink(missing_ok=True)
                raise ErrorRespuesta(
                    f"Tamaño descargado ({real}) ≠ Content-Length ({esperado})"
                )
        except ValueError:
            log.debug(f"Content-Length no numérico: {content_length!r}")

    with open(parcial, "rb") as f:
        firma = f.read(7)
    if not firma.startswith(b"Rar!\x1a\x07"):
        parcial.unlink(missing_ok=True)
        raise ErrorRespuesta("Firma RAR inválida (archivo corrupto o no-rar)")

    parcial.replace(destino)
    return real


# ============================================================
# BLOQUE 9 — ¿Está completo el archivo local?
# ============================================================

def esta_completo(tarea: Tarea) -> bool:
    """True si el archivo existe y su tamaño coincide con el declarado.

    Si el portal no declara 'size', se considera incompleto y se re-descarga.
    """
    if not tarea.destino.is_file():
        return False
    if tarea.size is None:
        return False
    return tarea.destino.stat().st_size == tarea.size


# ============================================================
# BLOQUE 10 — CLI, filtros, orquestación
# ============================================================

def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="descargar_aduanas.py",
        description=(
            "Descarga los .rar de Aduanas publicados en datos.gob.cl "
            "y los organiza por categoría (Exportaciones / Importaciones / Otros)."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Nomenclatura de archivos:\n"
            "  <proceso>-<mes>-<año>-<id>.rar\n"
            "  proceso ∈ {export, import, bult, docs, otros}\n\n"
            "Estructura destino:\n"
            "  Exportaciones/  Importaciones/\n"
            "  Otros/bult/  Otros/docs/  Otros/otros/\n\n"
            "Ejemplos:\n"
            "  descargar_aduanas.py --dry-run\n"
            "  descargar_aduanas.py --solo-anio 2024 -v\n"
            "  descargar_aduanas.py --file 2024 --file import\n"
            "  descargar_aduanas.py --forzar --solo-anio 2024\n"
        ),
    )
    p.add_argument("-v", "--verbose", action="store_true",
                   help="Muestra mensajes de depuración")
    p.add_argument("--file", action="append", default=[], metavar="PATRON",
                   help="Filtra por substring del nombre de archivo destino "
                        "(case-insensitive). Repetible.")
    p.add_argument("--solo-anio", action="append", default=[], metavar="AAAA",
                   help="Filtra por año (4 dígitos). Repetible.")
    p.add_argument("--dry-run", action="store_true",
                   help="Muestra el plan sin descargar ni crear carpetas/log")
    p.add_argument("--forzar", action="store_true",
                   help="Re-descarga aunque el archivo exista")
    return p.parse_args(argv)


def filtrar_tareas(tareas: list[Tarea], args: argparse.Namespace,
                   log: Logger) -> list[Tarea]:
    resultado = tareas

    if args.solo_anio:
        validos = {a for a in args.solo_anio if re.fullmatch(r"20\d{2}", a)}
        invalidos = set(args.solo_anio) - validos
        if invalidos:
            log.aviso(f"--solo-anio ignorados (no son año válido): {sorted(invalidos)}")
        if validos:
            resultado = [t for t in resultado if t.anio in validos]
            log.info(f"Filtro --solo-anio {sorted(validos)}: "
                     f"{len(resultado)} tareas")

    if args.file:
        patrones = [p.lower() for p in args.file if p]
        if patrones:
            resultado = [
                t for t in resultado
                if any(p in t.destino.name.lower() for p in patrones)
            ]
            log.info(f"Filtro --file {patrones}: {len(resultado)} tareas")

    return resultado


def preparar_destino(log: Logger) -> None:
    """Verifica el padre y crea las subcarpetas de clasificación si faltan."""
    if not DESTINO.parent.exists():
        raise ErrorEstructura(
            f"No existe el directorio padre: {DESTINO.parent}\n"
            f"Créalo antes de continuar."
        )

    for c in CATEGORIAS:
        sub = DESTINO / c
        if not sub.exists():
            sub.mkdir(parents=True)
            log.aviso(f"Creada carpeta faltante: {sub}")

    for s in SUBCARPETAS_OTROS:
        sub = DESTINO / CATEGORIA_OTROS / s
        if not sub.exists():
            sub.mkdir(parents=True)
            log.aviso(f"Creada subcarpeta faltante: {sub}")


def mostrar_plan(tareas: list[Tarea], log: Logger) -> None:
    log.info(f"[dry-run] {len(tareas)} tareas planificadas")
    total = sum(t.size for t in tareas if t.size)
    sin_size = sum(1 for t in tareas if t.size is None)
    log.info(f"[dry-run] Tamaño declarado: {total / 1e9:.2f} GB "
             f"({sin_size} sin tamaño declarado)")
    for i, t in enumerate(tareas, 1):
        size_txt = f"{t.size / 1e6:.1f} MB" if t.size else "?"
        estado = "OK-existe" if esta_completo(t) else "descargar"
        log.info(f"[dry-run] [{i}/{len(tareas)}] "
                 f"{t.relativa}  ({size_txt}) → {estado}")


@dataclass
class Resumen:
    bajados: int = 0
    omitidos: int = 0
    fallidos: int = 0
    bytes_bajados: int = 0
    minutos: float = 0.0


def ejecutar(tareas: list[Tarea], args: argparse.Namespace,
             log: Logger) -> Resumen:
    r = Resumen()
    inicio = time.time()
    total = len(tareas)

    for i, t in enumerate(tareas, 1):
        if not args.forzar and esta_completo(t):
            r.omitidos += 1
            log.debug(f"[{i}/{total}] omitido: {t.relativa}")
            continue

        for intento in range(1, REINTENTOS + 1):
            try:
                n = descargar(t, log)
                r.bajados += 1
                r.bytes_bajados += n
                log.ok(f"[{i}/{total}] {t.relativa} ({n / 1e6:.1f} MB)")
                break
            except (ErrorAduanas, OSError) as e:
                if intento == REINTENTOS:
                    r.fallidos += 1
                    log.error(f"[{i}/{total}] FALLÓ {t.relativa}: "
                              f"{type(e).__name__}: {e}")
                else:
                    log.aviso(f"[{i}/{total}] intento {intento}/{REINTENTOS} "
                              f"falló ({type(e).__name__}). Reintento…")
                    time.sleep(ESPERA_BASE * intento)

    r.minutos = (time.time() - inicio) / 60
    return r


# ============================================================
# BLOQUE 11 — Resumen y salida
# ============================================================

def imprimir_resumen(r: Resumen, log: Logger) -> None:
    log.info("")
    log.info(f"Descargados: {r.bajados} | "
             f"omitidos: {r.omitidos} | "
             f"fallidos: {r.fallidos}")
    log.info(f"{r.bytes_bajados / 1e9:.2f} GB en {r.minutos:.1f} min")
    log.info(f"Log: {LOG_FILE}")


def main(argv=None) -> int:
    args = parse_args(argv)
    log = Logger(verbose=args.verbose)

    # 1. Catálogo
    try:
        log.info("Consultando catálogo de datos.gob.cl…")
        datasets = catalogo(log)
        log.ok(f"{len(datasets)} datasets encontrados")
    except ErrorAduanas as e:
        log.error(f"[{type(e).__name__}] {e}")
        return 1

    # 2. Tareas
    try:
        log.info("Construyendo tareas (.rar)…")
        tareas = construir_tareas(datasets, log)
    except ErrorAduanas as e:
        log.error(f"[{type(e).__name__}] {e}")
        return 1

    # 3. Filtros
    tareas = filtrar_tareas(tareas, args, log)
    if not tareas:
        log.aviso("Sin tareas tras aplicar filtros. Nada que hacer.")
        return 0

    # 4. Dry-run: no toca disco ni abre log
    if args.dry_run:
        mostrar_plan(tareas, log)
        return 0

    # 5. Recién ahora creamos destino y log
    try:
        preparar_destino(log)
    except ErrorAduanas as e:
        log.error(f"[{type(e).__name__}] {e}")
        return 1

    log.archivo = LOG_FILE
    log.abrir()
    try:
        log.info(f"Destino: {DESTINO}")
        log.info(f"Tareas a procesar: {len(tareas)}")
        r = ejecutar(tareas, args, log)
        imprimir_resumen(r, log)
    finally:
        log.cerrar()

    return 1 if r.fallidos else 0


if __name__ == "__main__":
    sys.exit(main())