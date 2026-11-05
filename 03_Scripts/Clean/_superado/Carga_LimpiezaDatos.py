
#Trabajo con Datos. Del Sistema fuente a la Extracción y Carga

import pandas as pd
import os #para trabjar con el sistema operativo
import re #para detectar año y mes en los nombres
import json #para leer los encabezados oficiales
import csv #para desactivar el tratamiento de comillas al leer

# Carpeta raíz donde están los .txt, cada uno dentro de su propia carpeta de
# año y tipo de procedimiento. El script la recorre completa por sí solo.
carpeta_origen = "/home/benja/Archivo.Personal/03_Proyectos/Actividades_Proyectos/Chile-Brasil_LogisticaYComercio/02_Datos/raw/SerNacAduanas"

# Carpeta donde se depositan los .csv ya estandarizados, agrupados en una
# subcarpeta por proceso y año (ej: Exportaciones2003, Importaciones2024).
carpeta_destino = "/home/benja/Archivo.Personal/03_Proyectos/Actividades_Proyectos/Chile-Brasil_LogisticaYComercio/02_Datos/interim/csv_estandarizado"

# Encabezados oficiales de Aduanas. Se leen del JSON del proyecto en vez de
# escribirlos aquí, porque son 84 + 6 + 7 + 178 nombres ya validados contra
# los datos reales.
ruta_layouts = "/home/benja/Archivo.Personal/03_Proyectos/Actividades_Proyectos/Chile-Brasil_LogisticaYComercio/02_Datos/external/aduanas/layout_dus.json"

# Diccionario Meses en el orden del año. El número sirve para que los archivos queden
# ordenados de enero a diciembre dentro de la carpeta.
MESES = {
    "enero": "01", "febrero": "02", "marzo": "03", "abril": "04",
    "mayo": "05", "junio": "06", "julio": "07", "agosto": "08",
    "septiembre": "09", "octubre": "10", "noviembre": "11", "diciembre": "12",
}

# Abreviaturas que aparecen en algunos nombres de archivo de Aduanas
# (ej: "jun-2018-impo", "2018-mar-impo").
MESES_ABREVIADOS = {
    "ene": "01", "feb": "02", "mar": "03", "abr": "04",
    "may": "05", "jun": "06", "jul": "07", "ago": "08",
    "sep": "09", "sept": "09", "oct": "10", "nov": "11", "dic": "12",
}

# Cada combinación de proceso y subtipo usa un layout distinto, con distinta
# cantidad de columnas. Verificado en archivos reales de 2003 a 2026:
#   exportación principal      -> 84 columnas
#   exportación bultos         ->  6 columnas
#   exportación doc. transporte->  7 columnas
#   importación                -> 178 columnas
LAYOUT_POR_TIPO = {
    ("exportacion", "principal"): "DUS",
    ("exportacion", "bultos"): "DUS BULTOS",
    ("exportacion", "doctransporte"): "DUS DOC TRANSP",
    ("importacion", "principal"): "DIN",
}


def cargar_encabezados(ruta_layouts):
    """Devuelve el diccionario de layouts oficiales: nombre -> lista de campos."""
    with open(ruta_layouts, encoding="utf-8") as f:
        return json.load(f)["layouts"]


def identificar_archivo(ruta_txt):
    """Deduce proceso, año, mes y subtipo a partir de la ruta del archivo.

    Busca primero en el nombre del archivo y, si no encuentra el dato, en la
    ruta completa (la carpeta contenedora trae el año y el tipo de proceso).
    Devuelve None si no logra identificarlo, para que el archivo se reporte
    y se salte en vez de procesarse mal.
    """
    nombre = os.path.basename(ruta_txt).lower()
    ruta = ruta_txt.lower()

    # --- proceso: exportación o importación ---
    if "exporta" in nombre:
        proceso = "exportacion"
    elif "importa" in nombre:
        proceso = "importacion"
    elif "exporta" in ruta:
        proceso = "exportacion"
    elif "importa" in ruta:
        proceso = "importacion"
    else:
        return None

    # --- año: 4 dígitos que empiecen en 19 o 20 ---
    anio = re.search(r"(19|20)\d{2}", nombre) or re.search(r"(19|20)\d{2}", ruta) # Busca primero en el nombre del archivo y, si no lo encuentra, en la ruta completa.
    if not anio:
        return None
    anio = anio.group(0) # Extrae el año encontrado como cadena de texto.

    # --- mes: nombre completo, o abreviatura como palabra suelta ---
    mes_num = None
    mes_nombre = None
    for texto in (nombre, ruta):
        for m, num in MESES.items(): #ciclo para recorrer el diccionario de meses y buscar coincidencias en el nombre del archivo o en la ruta.
            if m in texto:
                mes_num, mes_nombre = num, m
                break
        if mes_num:
            break
    if not mes_num:
        for texto in (nombre, ruta):
            for abrev, num in MESES_ABREVIADOS.items():
                if re.search(rf"\b{abrev}\b", texto):
                    mes_num = num
                    mes_nombre = [k for k, v in MESES.items() if v == num][0]
                    break
            if mes_num:
                break
    if not mes_num:
        return None

    # --- subtipo: bultos, documentos de transporte, o el archivo principal ---
    if "bulto" in nombre:
        subtipo = "bultos"
    elif "transporte" in nombre:
        subtipo = "doctransporte"
    else:
        subtipo = "principal"

    return {
        "proceso": proceso,
        "anio": anio,
        "mes_num": mes_num,
        "mes_nombre": mes_nombre,
        "subtipo": subtipo,
    }


def convertir_txt_a_csv(ruta_txt, ruta_csv, encabezados):
    """Convierte un .txt de Aduanas a .csv aplicando los encabezados oficiales.
    Correcciones respecto de la lectura por defecto, verificadas leyendo el
    .txt en crudo:
      - sep=';'            -> el delimitador real es punto y coma, no coma.
      - encoding='latin-1' -> el archivo viene en ISO-8859-1, no UTF-8.
      - header=None + names -> el archivo no trae fila de encabezado, así que
        los nombres oficiales se asignan directamente al leer.
      - dtype=str          -> evita que pandas convierta a número los códigos
        con ceros a la izquierda (arancel, puerto, comuna) y los deforme.
      - quoting=csv.QUOTE_NONE -> las glosas de Aduanas traen comillas dobles
        sueltas (ej: "Mercancias mas de un nombre"). Por defecto pandas las
        interpreta como delimitador de texto: si quedan impares, sigue leyendo
        hacia la linea siguiente y fusiona registros o revienta con
        ParserError. Con QUOTE_NONE la comilla es un caracter mas.

    Antes de escribir valida que la cantidad de columnas coincida con el
    layout esperado; si no coincide, no escribe nada y avisa.
    """
    df = pd.read_csv(ruta_txt, sep=';', encoding='latin-1',
                     header=None, dtype=str, quoting=csv.QUOTE_NONE)

    if len(df.columns) != len(encabezados):
        print(f"   -> aviso: tiene {len(df.columns)} columnas y el layout "
              f"esperaba {len(encabezados)}. No se escribe el archivo.")
        return False

    df.columns = encabezados

    # Escritura atómica: primero a un archivo .parcial y solo al terminar se
    # renombra al nombre definitivo. Si el proceso se interrumpe a mitad de
    # camino, no queda un .csv truncado que la próxima corrida daría por
    # bueno y saltaría.
    ruta_parcial = ruta_csv + ".parcial"
    df.to_csv(ruta_parcial, index=False, encoding='utf-8')
    os.replace(ruta_parcial, ruta_csv)
    return True


def procesar_todo(carpeta_origen, carpeta_destino, ruta_layouts):
    """Recorre la carpeta de origen, identifica cada .txt y lo deja convertido
    en la subcarpeta de su proceso y año.

    Resultado: una carpeta por proceso y año (Exportaciones2003,
    Importaciones2024...) con todos los meses juntos, nombrados con el número
    de mes por delante para que queden ordenados de enero a diciembre.
    """
    layouts = cargar_encabezados(ruta_layouts)

    convertidos = omitidos = sin_identificar = fallidos = 0

    for raiz, carpetas, archivos in os.walk(carpeta_origen):
        for r in sorted(archivos):
            if not r.lower().endswith(".txt"):
                continue

            ruta_txt = os.path.join(raiz, r)
            info = identificar_archivo(ruta_txt)

            if info is None:
                print(f"No se pudo identificar: {r}")
                sin_identificar += 1
                continue

            clave = (info["proceso"], info["subtipo"])
            if clave not in LAYOUT_POR_TIPO:
                print(f"Sin layout definido para {clave}: {r}")
                sin_identificar += 1
                continue
            encabezados = layouts[LAYOUT_POR_TIPO[clave]]

            # Carpeta de salida: un directorio por proceso y año.
            if info["proceso"] == "exportacion":
                nombre_carpeta = f"Exportaciones{info['anio']}"
            else:
                nombre_carpeta = f"Importaciones{info['anio']}"

            destino = os.path.join(carpeta_destino, nombre_carpeta)
            os.makedirs(destino, exist_ok=True)

            # Nombre del csv: proceso_año_NN_mes[_subtipo].csv
            sufijo = "" if info["subtipo"] == "principal" else f"_{info['subtipo']}"
            nombre_csv = (f"{info['proceso']}_{info['anio']}_"
                          f"{info['mes_num']}_{info['mes_nombre']}{sufijo}.csv")
            ruta_csv = os.path.join(destino, nombre_csv)

            # Si ya fue convertido antes, no se rehace: permite volver a
            # correr el script tras extraer más archivos sin repetir trabajo.
            if os.path.exists(ruta_csv):
                omitidos += 1
                continue

            print(f"Procesando {r}")
            print(f"   -> {nombre_carpeta}/{nombre_csv}")

            try:
                if convertir_txt_a_csv(ruta_txt, ruta_csv, encabezados):
                    convertidos += 1
                else:
                    fallidos += 1
            except Exception as e:
                print(f"   -> error al procesar {r}")
                fallidos += 1
                import traceback
                traceback.print_exc()

    print(f"\nConvertidos: {convertidos} | ya existían: {omitidos} | "
          f"sin identificar: {sin_identificar} | con error: {fallidos}")
    print(f"Salida en: {carpeta_destino}")


if __name__ == "__main__":
    procesar_todo(carpeta_origen, carpeta_destino, ruta_layouts)
