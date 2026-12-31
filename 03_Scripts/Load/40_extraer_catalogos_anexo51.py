#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
LOAD - Extrae las tablas de códigos del Anexo 51 del Compendio de Normas
===============================================================================
Convierte el PDF del Anexo 51 en catálogos CSV y XLSX, listos para cargar a PostgreSQL
y usarlos como tablas de referencia contra los campos codificados del microdato.

Requiere pdftotext (paquete poppler-utils) y openpyxl.

Salida: 02_Datos/external/aduanas/catalogos/cat_<nombre>.csv y cat_<nombre>.xlsx
Uso:    python3 03_Scripts/Load/40_extraer_catalogos_anexo51.py
===============================================================================
"""
import csv
import re
import subprocess
import sys
import traceback
from pathlib import Path

try:
    import openpyxl
except ImportError:
    raise SystemExit("Se requiere openpyxl: pip install openpyxl")

RAIZ = Path(__file__).resolve().parents[2]
PDF = RAIZ / "01_Fuentes" / "Compendio de Normas. Anexo 51.pdf"
SALIDA = RAIZ / "02_Datos" / "external" / "aduanas" / "catalogos"

# Ruido de encabezado/pie que aparece en cada página del PDF.
RUIDO = re.compile(r"Compendio de Normas|aduana\.cl|^\s*Top\s*$|^\d+/8/26|^\s*$")


def texto_pdf() -> list[str]:
    try:
        r = subprocess.run(["pdftotext", "-layout", str(PDF), "-"],
                           capture_output=True, text=True, check=True)
        return r.stdout.splitlines()
    except FileNotFoundError:
        raise SystemExit("ERROR: Instale poppler-utils (pdftotext no encontrado)")
    except subprocess.CalledProcessError as e:
        print(f"Error procesando PDF: {e.stderr}")
        raise SystemExit("Revisar formato del PDF")


def seccion(lineas: list[str], anexo: str) -> list[str]:
    """Devuelve las líneas del contenido de un subanexo.

    El título aparece dos veces: en el índice y en el contenido. Se toma la
    última aparición, que es la del cuerpo del documento.
    """
    try:
        marcas = [i for i, l in enumerate(lineas) if f"Anexo {anexo}:" in l]
        if not marcas:
            return []
        ini = marcas[-1]
        # termina en el siguiente subanexo
        for j in range(ini + 1, len(lineas)):
            if re.search(r"Anexo 51-\d+:", lineas[j]):
                return [l for l in lineas[ini:j] if not RUIDO.search(l)]
        return [l for l in lineas[ini:] if not RUIDO.search(l)]
    except Exception as e:
        print(f"Error procesando sección {anexo}: {e}")
        return []


def pares_glosa_codigo(lineas: list[str], largo_cod: str = r"\d{2,3}") -> list[tuple]:
    """Tablas con la forma  DESCRIPCIÓN ..... CÓDIGO  (código al final)."""
    filas = []
    for l in lineas:
        m = re.match(rf"^\s*(.+?)\s{{2,}}({largo_cod})\s*$", l)
        if m:
            desc = m.group(1).strip()
            if desc and not desc.isupper() or desc.isupper():
                filas.append((m.group(2).strip(), desc))
    return filas


def codigo_primero(lineas: list[str]) -> list[tuple]:
    """Tablas con la forma  CÓDIGO   DESCRIPCIÓN   GLOSA  (código al inicio)."""
    filas = []
    for l in lineas:
        m = re.match(r"^\s*(\d{2})\s{2,}(.+?)(?:\s{2,}(\S.*?))?\s*$", l)
        if m:
            desc = m.group(2).strip()
            # descarta las filas de definiciones largas del final de la tabla
            if len(desc) < 70:
                filas.append((m.group(1), desc, (m.group(3) or "").strip()))
    return filas


def escribir(nombre: str, cabecera: list[str], filas: list[tuple]) -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    # deduplica conservando el primer valor visto por código
    vistos, unicas = set(), []
    for f in filas:
        if f[0] not in vistos:
            vistos.add(f[0])
            unicas.append(f)
    unicas = sorted(unicas, key=lambda x: x[0])
    
    # CSV
    ruta_csv = SALIDA / f"cat_{nombre}.csv"
    try:
        with open(ruta_csv, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(cabecera)
            w.writerows(unicas)
        print(f"  cat_{nombre}.csv  {len(unicas):>4} códigos")
    except Exception as e:
        print(f"Error escribiendo CSV: {e}")
    
    # XLSX
    ruta_xlsx = SALIDA / f"cat_{nombre}.xlsx"
    try:
        libro = openpyxl.Workbook()
        hoja = libro.active
        hoja.title = "Catalogo"
        hoja.append(cabecera)
        for fila in unicas:
            hoja.append(fila)
        libro.save(ruta_xlsx)
        print(f"  cat_{nombre}.xlsx  {len(unicas):>4} códigos")
    except Exception as e:
        print(f"Error escribiendo XLSX: {e}")


def main():
    try:
        if not PDF.exists():
            raise FileNotFoundError(f"No se encuentra el PDF: {PDF}")
        lineas = texto_pdf()
        print(f"Anexo 51 leído: {len(lineas):,} líneas\n")

        # --- tablas con el código al final de la línea ---
        escribir("tipo_operacion", ["codigo", "glosa"],
                 pares_glosa_codigo(seccion(lineas, "51-2"), r"\d{3}"))
        escribir("via_transporte", ["codigo", "glosa"],
                 pares_glosa_codigo(seccion(lineas, "51-13")))
        escribir("clausula_venta", ["codigo", "glosa"],
                 pares_glosa_codigo(seccion(lineas, "51-21")))
        escribir("forma_pago", ["codigo", "glosa"],
                 pares_glosa_codigo(seccion(lineas, "51-22")))
        escribir("modalidad_venta", ["codigo", "glosa"],
                 pares_glosa_codigo(seccion(lineas, "51-26")))

        # --- tablas con el código al inicio ---
        escribir("tipo_bulto", ["codigo", "descripcion", "glosa"],
                 codigo_primero(seccion(lineas, "51-23")))

        print(f"\nSalida en {SALIDA.relative_to(RAIZ)}")
        print("Pendientes de parseo por su formato irregular en el PDF: "
              "51-1 aduanas, 51-9 países, 51-11 puertos, 51-24 unidades, "
              "51-34 acuerdos.")
    
    except Exception as e:
        print("\nERROR:", file=sys.stderr)
        traceback.print_exc()
        raise SystemExit(1)


if __name__ == "__main__":
    main()
