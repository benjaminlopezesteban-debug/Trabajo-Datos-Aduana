#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AUDITORÍA - Evaluación espejo de los datos procesados contra las fuentes crudas.

Compara, para cada tipo (Export, Bultos, Docs, Import):
  1. los archivos .txt crudos en 02_Datos/raw/SerNacAduanas (existencia, ancho,
     duplicados de un mismo mes);
  2. los CSV procesados en 02_Datos/processed/ServNacAduan (existencia,
     columnas, esquema, cantidad de filas);
  3. los registros `_registro_<tipo>.csv` (existencia, estado, filas).

Es una auditoría de solo lectura sobre los datos: no regenera ni modifica
archivos procesados. Escribe dos salidas de diagnóstico:
    02_Datos/processed/ServNacAduan/_evaluacion_espejo.csv
    02_Datos/processed/ServNacAduan/_evaluacion_espejo.md

Uso:
    python3 03_Scripts/Auditoria/300_evaluar_espejo.py
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from datetime import datetime
from importlib import import_module
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
RAW = RAIZ / "02_Datos" / "raw" / "SerNacAduanas"
PROCESSED = RAIZ / "02_Datos" / "processed" / "ServNacAduan"
SALIDA_CSV = PROCESSED / "_evaluacion_espejo.csv"
SALIDA_MD = PROCESSED / "_evaluacion_espejo.md"

# Se reutiliza la misma identificación de periodo y conteo de columnas que usan
# los normalizadores, para que la auditoría no tenga una lógica distinta.
sys.path.insert(0, str(RAIZ / "03_Scripts" / "Clean"))
import comun  # noqa: E402

MESES_NOMBRE = {
    1: "enero", 2: "febrero", 3: "marzo", 4: "abril", 5: "mayo", 6: "junio",
    7: "julio", 8: "agosto", 9: "septiembre", 10: "octubre",
    11: "noviembre", 12: "diciembre",
}

# tipo de salida -> configuración de identificación
SALIDAS = {
    "Export": {
        "carpeta": "Export", "sufijo": "", "registro": "_registro_dus.csv",
        "tipo_registro": "dus", "esquema": "dus",
    },
    "Bultos": {
        "carpeta": "Bultos", "sufijo": "_bultos",
        "registro": "_registro_bultos.csv", "tipo_registro": "bultos",
        "esquema": "bultos",
    },
    "Docs": {
        "carpeta": "Docs", "sufijo": "_doctransp",
        "registro": "_registro_doctransp.csv", "tipo_registro": "doctransp",
        "esquema": "doctransp",
    },
    "Import": {
        "carpeta": "Import", "sufijo": "", "registro": None,
        "tipo_registro": None, "esquema": "din",
    },
}

REGISTROS_IMPORT = ["_registro_din.csv", "_registro_din_antiguo.csv"]


def _cargar_esquemas() -> dict[str, list[str]]:
    """Importa los ESQUEMA de los normalizadores para validar cabeceras."""
    modulos = {
        "dus": "50_normalizar_dus",
        "bultos": "60_normalizar_bultos",
        "doctransp": "70_normalizar_doctransp",
        "din": "80_normalizar_din",
    }
    esquemas = {}
    for clave, nombre in modulos.items():
        mod = import_module(nombre)
        esquemas[clave] = list(mod.ESQUEMA)
    return esquemas


def _clasificar(proceso: str, ancho: int) -> tuple[str, str] | None:
    """Devuelve (tipo_salida, tipo_registro) según proceso y ancho."""
    if proceso == "exportacion":
        if ancho == 84:
            return "Export", "dus"
        if ancho == 6:
            return "Bultos", "bultos"
        if ancho == 7:
            return "Docs", "doctransp"
    elif proceso == "importacion":
        if ancho == 178:
            return "Import", "din"
        if 150 <= ancho < 178:
            return "Import", "din_antiguo"
    return None


def _filas_csv(ruta: Path) -> int:
    """Cuenta filas de datos de un CSV sin cargarlo en memoria."""
    with open(ruta, "rb") as fh:
        fh.readline()  # cabecera
        total = 0
        ultimo = b"\n"
        while True:
            bloque = fh.read(1024 * 1024)
            if not bloque:
                break
            total += bloque.count(b"\n")
            ultimo = bloque[-1:]
        if ultimo != b"\n":
            total += 1
        return total


def _cabecera_csv(ruta: Path) -> list[str]:
    with open(ruta, encoding="utf-8-sig", newline="") as fh:
        return next(csv.reader(fh))


def _leer_registros() -> tuple[list[dict], dict[tuple[str, int, int], list[dict]]]:
    """Carga todos los _registro_*.csv y los indexa por periodo.

    No se indexa solo por nombre de archivo: hay .txt con el mismo nombre en
    carpetas de años distintos (p. ej. ``MAR - Exportaciones.txt``), de modo
    que un match por nombre atribuiría a un año el registro de otro.
    """
    todas: list[dict] = []
    por_periodo: dict[tuple[str, int, int], list[dict]] = defaultdict(list)

    archivos_registro = []
    for cfg in SALIDAS.values():
        if cfg["registro"]:
            archivos_registro.append((cfg["carpeta"], cfg["registro"]))
    archivos_registro += [("Import", r) for r in REGISTROS_IMPORT]

    for carpeta, nombre in archivos_registro:
        ruta = PROCESSED / carpeta / nombre
        if not ruta.exists():
            continue
        with open(ruta, encoding="utf-8-sig", newline="") as fh:
            for fila in csv.DictReader(fh):
                tipo = (fila.get("tipo") or "").strip()
                archivo = (fila.get("archivo_origen") or "").strip()
                try:
                    anio = int(float(fila.get("anio", "")))
                    mes = int(float(fila.get("mes", "")))
                except (TypeError, ValueError):
                    continue
                fila["_registro"] = nombre
                fila["_tipo"] = tipo
                todas.append(fila)
                por_periodo[(tipo, anio, mes)].append(fila)
    return todas, por_periodo


def _meses_entre(ini: tuple[int, int], fin: tuple[int, int]) -> list[tuple[int, int]]:
    meses = []
    anio, mes = ini
    while (anio, mes) <= fin:
        meses.append((anio, mes))
        anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)
    return meses


def _comprimir_periodos(periodos: list[tuple[int, int]]) -> str:
    """Lista legible de periodos, agrupando rangos consecutivos."""
    if not periodos:
        return ""
    periodos = sorted(set(periodos))
    def siguiente(p: tuple[int, int]) -> tuple[int, int]:
        return (p[0] + 1, 1) if p[1] == 12 else (p[0], p[1] + 1)

    bloques: list[str] = []
    ini = fin = periodos[0]
    for p in periodos[1:]:
        if p == siguiente(fin):
            fin = p
        else:
            bloques.append((ini, fin))
            ini = fin = p
    bloques.append((ini, fin))
    partes = []
    for a, b in bloques:
        fa = f"{a[0]}-{a[1]:02d}"
        fb = f"{b[0]}-{b[1]:02d}"
        partes.append(fa if a == b else f"{fa}..{fb}")
    return ", ".join(partes)


def auditar() -> tuple[list[dict], dict]:
    esquemas = _cargar_esquemas()
    registros_todos, registros_por_periodo = _leer_registros()

    fuentes: list[dict] = []
    no_identificados: list[str] = []
    anchos_desconocidos: list[str] = []

    for ruta in sorted(RAW.rglob("*.txt")):
        if not ruta.is_file():
            continue
        info = comun.identificar(ruta)
        if info is None:
            no_identificados.append(str(ruta.relative_to(RAIZ)))
            continue
        try:
            ancho = comun.contar_columnas(ruta)
        except Exception as exc:  # archivo ilegible
            anchos_desconocidos.append(f"{ruta.relative_to(RAIZ)} ({exc})")
            continue
        clas = _clasificar(info["proceso"], ancho)
        if clas is None:
            anchos_desconocidos.append(
                f"{ruta.relative_to(RAIZ)} (proceso={info['proceso']}, ancho={ancho})")
            continue
        tipo_salida, tipo_registro = clas
        fuentes.append({
            "tipo": tipo_salida,
            "tipo_registro": tipo_registro,
            "proceso": info["proceso"],
            "anio": info["anio"],
            "mes": info["mes"],
            "archivo_crudo": ruta.name,
            "ruta_cruda": str(ruta.relative_to(RAIZ)),
            "columnas_crudo": ancho,
            "ruta_obj": ruta,
        })

    # Duplicados de fuente: mismo tipo/año/mes con más de un .txt
    duplicados: dict[tuple[str, int, int], list[str]] = defaultdict(list)
    for f in fuentes:
        duplicados[(f["tipo"], f["anio"], f["mes"])].append(f["archivo_crudo"])
    duplicados = {k: v for k, v in duplicados.items() if len(v) > 1}

    detalle: list[dict] = []
    cache_csv: dict[Path, dict] = {}

    for f in sorted(fuentes, key=lambda x: (x["tipo"], x["anio"], x["mes"], x["archivo_crudo"])):
        tipo = f["tipo"]
        cfg = SALIDAS[tipo]
        info = {"proceso": f["proceso"], "anio": f["anio"], "mes": f["mes"]}
        ruta_proc = comun.ruta_salida(cfg["carpeta"], info, cfg["sufijo"])
        archivo_proc = str(ruta_proc.relative_to(PROCESSED))

        if ruta_proc not in cache_csv:
            if ruta_proc.exists():
                cab = _cabecera_csv(ruta_proc)
                clave_esquema = cfg["esquema"]
                cache_csv[ruta_proc] = {
                    "existe": True,
                    "columnas_csv": len(cab),
                    "esquema_ok": cab == esquemas[clave_esquema],
                    "filas_csv": _filas_csv(ruta_proc),
                }
            else:
                cache_csv[ruta_proc] = {
                    "existe": False, "columnas_csv": None,
                    "esquema_ok": None, "filas_csv": None,
                }
        datos_proc = cache_csv[ruta_proc]

        # Registro: se busca en el mismo tipo y periodo. Si hay más de una fila
        # (fuentes duplicadas de un mes), se desempata por nombre de archivo.
        tipo_reg = f["tipo_registro"]
        candidatas = registros_por_periodo.get((tipo_reg, f["anio"], f["mes"]), [])
        fila_reg = None
        if len(candidatas) == 1:
            fila_reg = candidatas[0]
        elif len(candidatas) > 1:
            for candidata in candidatas:
                if (candidata.get("archivo_origen") or "").strip() == f["archivo_crudo"]:
                    fila_reg = candidata
                    break

        obs: list[str] = []
        if not datos_proc["existe"]:
            obs.append("sin_salida_procesada")
        if datos_proc["existe"] and not datos_proc["esquema_ok"]:
            obs.append("esquema_csv_distinto")
        if fila_reg is None:
            obs.append("sin_registro")
            estado_reg = ""
            filas_reg = None
        else:
            estado_reg = (fila_reg.get("estado") or "").strip()
            try:
                filas_reg = int(float(fila_reg.get("filas", "") or 0))
            except (TypeError, ValueError):
                filas_reg = None
            if estado_reg not in ("ok", "ya existe"):
                obs.append(f"estado_registro={estado_reg}")
            if (datos_proc["existe"] and filas_reg is not None
                    and datos_proc["filas_csv"] != filas_reg):
                obs.append(f"filas_distintas(csv={datos_proc['filas_csv']},reg={filas_reg})")
        if (tipo, f["anio"], f["mes"]) in duplicados:
            obs.append(f"fuente_duplicada(n={len(duplicados[(tipo, f['anio'], f['mes'])])})")

        detalle.append({
            "tipo": tipo,
            "anio": f["anio"],
            "mes": f["mes"],
            "periodo": f"{f['anio']}-{f['mes']:02d}",
            "archivo_crudo": f["archivo_crudo"],
            "columnas_crudo": f["columnas_crudo"],
            "archivo_procesado": archivo_proc,
            "existe_procesado": "si" if datos_proc["existe"] else "no",
            "columnas_csv": datos_proc["columnas_csv"] if datos_proc["columnas_csv"] is not None else "",
            "esquema_ok": "" if datos_proc["esquema_ok"] is None else ("si" if datos_proc["esquema_ok"] else "no"),
            "filas_csv": datos_proc["filas_csv"] if datos_proc["filas_csv"] is not None else "",
            "tipo_registro": tipo_reg,
            "en_registro": "si" if fila_reg is not None else "no",
            "estado_registro": estado_reg,
            "filas_registro": filas_reg if filas_reg is not None else "",
            "coincide_filas": ("si" if (datos_proc["existe"] and filas_reg is not None
                                        and datos_proc["filas_csv"] == filas_reg)
                               else ("no" if (datos_proc["existe"] and filas_reg is not None) else "")),
            "observaciones": "; ".join(obs),
        })

    # Archivos procesados que no corresponden a ninguna fuente identificada
    esperados = {d["archivo_procesado"] for d in detalle if d["existe_procesado"] == "si"}
    huerfanos_procesados: list[str] = []
    for tipo, cfg in SALIDAS.items():
        carpeta = PROCESSED / cfg["carpeta"]
        if not carpeta.exists():
            continue
        for ruta in sorted(carpeta.rglob("*.csv")):
            if ruta.name.startswith("_registro_"):
                continue
            # Los ensayos (p. ej. dataset_transformado_ensayo.csv) son salidas
            # del prototipo de anexos, no tablas mensuales de una fuente cruda.
            if "_ensayo" in ruta.stem:
                continue
            rel = str(ruta.relative_to(PROCESSED))
            if rel not in esperados:
                huerfanos_procesados.append(rel)

    meta = {
        "no_identificados": no_identificados,
        "anchos_desconocidos": anchos_desconocidos,
        "duplicados": duplicados,
        "huerfanos_procesados": huerfanos_procesados,
        "esquemas": esquemas,
        "registros_todos": registros_todos,
        "registros_por_periodo": registros_por_periodo,
    }
    return detalle, meta


def escribir_csv(detalle: list[dict], ruta: Path) -> None:
    campos = [
        "tipo", "anio", "mes", "periodo", "archivo_crudo", "columnas_crudo",
        "archivo_procesado", "existe_procesado", "columnas_csv", "esquema_ok",
        "filas_csv", "tipo_registro", "en_registro", "estado_registro",
        "filas_registro", "coincide_filas", "observaciones",
    ]
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(detalle)


def escribir_md(detalle: list[dict], meta: dict, ruta: Path) -> None:
    tipos = list(SALIDAS)
    lineas = [
        "# Evaluación espejo — fuente cruda vs. procesado vs. registro",
        "",
        f"Generado: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "Auditoría de solo lectura. No se regeneró ni modificó ningún archivo de datos.",
        "",
        "## Resumen por tipo",
        "",
        "| Tipo | .txt crudos | Meses únicos | Meses con CSV | Meses sin CSV | CSV con esquema distinto | En registro | Filas CSV != registro |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for tipo in tipos:
        filas = [d for d in detalle if d["tipo"] == tipo]
        unique_keys = {(d["anio"], d["mes"]) for d in filas}
        con_csv = {(d["anio"], d["mes"]) for d in filas if d["existe_procesado"] == "si"}
        sin_csv = unique_keys - con_csv
        mal_esquema = sum(1 for d in filas if d["esquema_ok"] == "no")
        en_reg = sum(1 for d in filas if d["en_registro"] == "si")
        mal_filas = sum(1 for d in filas if d["coincide_filas"] == "no")
        lineas.append(
            f"| {tipo} | {len(filas)} | {len(unique_keys)} | {len(con_csv)} | "
            f"{len(sin_csv)} | {mal_esquema} | {en_reg} | {mal_filas} |"
        )

    # Brechas de salida
    lineas += ["", "## Meses sin archivo procesado", ""]
    hay_brecha = False
    for tipo in tipos:
        filas = [d for d in detalle if d["tipo"] == tipo]
        faltan = sorted({(d["anio"], d["mes"]) for d in filas
                         if d["existe_procesado"] == "no"})
        if faltan:
            hay_brecha = True
            etiqueta = "mes" if len(faltan) == 1 else "meses"
            lineas.append(f"- **{tipo}**: {len(faltan)} {etiqueta} — {_comprimir_periodos(faltan)}")
    if not hay_brecha:
        lineas.append("- Sin meses faltantes.")

    # Brechas en la propia fuente cruda (rango observado)
    lineas += ["", "## Meses sin fuente cruda dentro del rango observado", ""]
    hay_brecha_cruda = False
    for tipo in tipos:
        filas = [d for d in detalle if d["tipo"] == tipo]
        claves = sorted({(d["anio"], d["mes"]) for d in filas})
        if not claves:
            continue
        todos = _meses_entre(claves[0], claves[-1])
        faltan = [p for p in todos if p not in set(claves)]
        if faltan:
            hay_brecha_cruda = True
            etiqueta = "mes" if len(faltan) == 1 else "meses"
            lineas.append(f"- **{tipo}**: {len(faltan)} {etiqueta} — {_comprimir_periodos(faltan)}")
    if not hay_brecha_cruda:
        lineas.append("- Sin meses faltantes en el rango observado.")

    # Duplicados de fuente
    lineas += ["", "## Fuentes duplicadas (mismo tipo/año/mes con más de un .txt)", ""]
    if meta["duplicados"]:
        for (tipo, anio, mes), archivos in sorted(meta["duplicados"].items()):
            lineas.append(f"- **{tipo} {anio}-{mes:02d}** ({len(archivos)}): "
                          + ", ".join(f"`{a}`" for a in archivos))
    else:
        lineas.append("- Sin duplicados.")

    # Registro: entradas sin archivo o sin fuente
    lineas += ["", "## Inconsistencias de registro", ""]
    problemas = []
    # (a) registro cuya salida no existe o estado raro
    for fila in meta["registros_todos"]:
        tipo_reg = (fila.get("tipo") or "").strip()
        archivo = (fila.get("archivo_origen") or "").strip()
        tipo_salida = {"dus": "Export", "bultos": "Bultos", "doctransp": "Docs",
                       "din": "Import", "din_antiguo": "Import"}.get(tipo_reg, tipo_reg)
        cfg = SALIDAS.get(tipo_salida)
        if not cfg:
            continue
        try:
            anio = int(float(fila.get("anio", "")))
            mes = int(float(fila.get("mes", "")))
        except (TypeError, ValueError):
            continue
        inf = {"proceso": "importacion" if tipo_salida == "Import" else "exportacion",
               "anio": anio, "mes": mes}
        ruta_proc = comun.ruta_salida(cfg["carpeta"], inf, cfg["sufijo"])
        if not ruta_proc.exists():
            problemas.append(
                f"- Registro `{fila['_registro']}` declara `{tipo_reg} {anio}-{mes:02d}` "
                f"(`{archivo}`) pero no existe el CSV procesado.")
        elif (fila.get("estado") or "").strip() not in ("ok", "ya existe"):
            problemas.append(
                f"- Registro `{fila['_registro']}` con estado "
                f"`{fila.get('estado')}` en `{archivo}`.")

    # (b) CSV procesados sin fila de registro
    for d in detalle:
        if d["existe_procesado"] == "si" and d["en_registro"] == "no":
            problemas.append(
                f"- Sin fila de registro para `{d['tipo']} {d['periodo']}` "
                f"(`{d['archivo_crudo']}` → `{d['archivo_procesado']}`).")

    # (c) CSV con filas distintas al registro
    for d in detalle:
        if d["coincide_filas"] == "no":
            problemas.append(
                f"- Filas distintas en `{d['tipo']} {d['periodo']}`: "
                f"CSV={d['filas_csv']} vs registro={d['filas_registro']} "
                f"(`{d['archivo_procesado']}`).")

    # (d) registro con estado no exitoso
    for d in detalle:
        if d["en_registro"] == "si" and d["estado_registro"] not in ("ok", "ya existe"):
            lineas_estado = (
                f"- Estado `{d['estado_registro']}` en `{d['tipo']} {d['periodo']}` "
                f"(`{d['archivo_crudo']}`).")
            if lineas_estado not in problemas:
                problemas.append(lineas_estado)

    # deduplicar preservando orden
    vistos = set()
    for p in problemas:
        if p not in vistos:
            vistos.add(p)
            lineas.append(p)
    if not problemas:
        lineas.append("- Sin inconsistencias de registro.")

    # Archivos procesados huérfanos
    lineas += ["", "## Archivos procesados sin fuente identificada", ""]
    if meta["huerfanos_procesados"]:
        for h in meta["huerfanos_procesados"]:
            lineas.append(f"- `{h}`")
    else:
        lineas.append("- Ninguno.")

    # Crudos no clasificables
    lineas += ["", "## Archivos crudos no clasificados", ""]
    if meta["no_identificados"] or meta["anchos_desconocidos"]:
        for x in meta["no_identificados"]:
            lineas.append(f"- No se pudo identificar periodo: `{x}`")
        for x in meta["anchos_desconocidos"]:
            lineas.append(f"- Ancho/proceso no reconocido: `{x}`")
    else:
        lineas.append("- Ninguno.")

    # Errores de registro por estado (filas únicas de los archivos de registro)
    estados = Counter(
        (fila.get("estado") or "").strip()
        for fila in meta["registros_todos"]
    )
    lineas += ["", "## Estados en los archivos de registro", ""]
    for estado, n in estados.most_common():
        lineas.append(f"- `{estado or '(vacío)'}`: {n}")

    lineas += ["", f"Detalle completo: `{SALIDA_CSV.relative_to(RAIZ)}`", ""]
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("\n".join(lineas), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="Evaluación espejo de datos procesados vs. crudos")
    ap.add_argument("--csv", type=Path, default=SALIDA_CSV)
    ap.add_argument("--md", type=Path, default=SALIDA_MD)
    args = ap.parse_args()

    detalle, meta = auditar()
    escribir_csv(detalle, args.csv)
    escribir_md(detalle, meta, args.md)
    print(f"Filas auditadas: {len(detalle)}")
    print(f"Salida CSV: {args.csv}")
    print(f"Salida MD : {args.md}")


if __name__ == "__main__":
    main()
