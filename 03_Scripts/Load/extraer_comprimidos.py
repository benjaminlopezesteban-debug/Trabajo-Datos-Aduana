#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

Descripción Breve del Script:
a) A que Parte del proceso pertenece el script 
    -Pertenece al flujo de trabajo de ingesta de datos, este script desarrolla el proceso de extracción (.rar .zip) y posterior carga en directorio.

b) Qué es lo que realiza el script - Flujo script
    - El script busca los archivos comprimidos (.rar o .zip), o volumenes multiparte a extraer.
    - Verifica si estan las herramientas necesarias para la extracción   

c) Cuales son los módulos o funcionalidades
    - Detectar_herramientas
    - Comando_extraccion
    - Listar_comprimidos
    - Ya_extraido

d) Con que otros Script se comunica. 
    El resultado de este script lo consumira el archivo de Carga_LimpiezaDatos, no es una comunicación directa como un protocolo. 
    Más bien el resultado de este script sera consumido en otro script que mediante el procesamiento y transformación estandariza los datos a trabajar. 

"""

import os
import re
import shutil
import subprocess
import sys

# Busqueda
CARPETA_ORIGEN = "/home/benja/Archivo.Personal/03_Proyectos/Actividades_Proyectos/Chile-Brasil_LogisticaYComercio/02_Datos/raw/SerNacAduanas"
# Patrón de volumen multiparte: nombre.partNN.rar
RE_MULTIPARTE = re.compile(r"^(.*)\.part(\d+)\.rar$", re.IGNORECASE)



# Detección herramientas
def detectar_herramientas():
    """Devuelve qué descompresores hay disponibles."""
    herramientas = {}
    for nombre in ("7zz", "7z", "unrar", "unar", "unzip"):
        ruta = shutil.which(nombre)
        if ruta:
            herramientas[nombre] = ruta
    return herramientas

#Extracción, arma el comando de Extracción Bash necesario para procesar los archivos según formato y disponibilidad. Es importante la normalización 
#de formatos y de nombre.
def comando_extraccion(archivo, destino, herramientas):
    """Arma el comando de extracción según el formato y lo disponible."""
    es_rar = archivo.lower().endswith(".rar")

    if es_rar:
        # unrar es el más fiable para RAR5 y multiparte
        if "unrar" in herramientas:
            return [herramientas["unrar"], "x", "-o+", "-idq", archivo, destino + os.sep]
        for siete in ("7zz", "7z"):
            if siete in herramientas:
                return [herramientas[siete], "x", "-y", f"-o{destino}", archivo]
        if "unar" in herramientas:
            return [herramientas["unar"], "-f", "-o", destino, archivo]
        return None

    # .zip
    if "unzip" in herramientas:
        return [herramientas["unzip"], "-o", "-q", archivo, "-d", destino]
    for siete in ("7zz", "7z"):
        if siete in herramientas:
            return [herramientas[siete], "x", "-y", f"-o{destino}", archivo]
    return None


# Devuelve los comprimidos a extraer, evita duplicación de trabajo y de archivos. 
def listar_comprimidos(carpeta_origen):
    pendientes = []
    for raiz, _, archivos in os.walk(carpeta_origen):
        for nombre in sorted(archivos):
            bajo = nombre.lower()
            if not (bajo.endswith(".rar") or bajo.endswith(".zip")):
                continue

            m = RE_MULTIPARTE.match(nombre)
            if m:
                # Solo la primera parte dispara la extracción del volumen
                if int(m.group(2)) != 1:
                    continue
                carpeta_destino = m.group(1)
            else:
                carpeta_destino = os.path.splitext(nombre)[0]

            pendientes.append((os.path.join(raiz, nombre),
                               os.path.join(raiz, carpeta_destino)))
    return pendientes

# Verifica si la carpeta de destino ya contiene algún txt, para no duplicar contenidos.
def ya_extraido(destino):
    if not os.path.isdir(destino):
        return False
    for _, _, archivos in os.walk(destino):
        if any(a.lower().endswith(".txt") for a in archivos):
            return True
    return False


def main():

    #detecta herramientas
    herramientas = detectar_herramientas()
    print("Descompresores detectados:",
          ", ".join(sorted(herramientas)) or "NINGUNO")

    #detecta si hay herramientas rar a descomprimir
    hay_rar = any(h in herramientas for h in ("unrar", "7zz", "7z", "unar"))
    if not hay_rar:
        print("\nFalta un descompresor de RAR. Instalar con:")
        print("    sudo apt install 7zip unrar")
        sys.exit(1)

    # Lista los archivos que son necesarios descomprimir
    pendientes = listar_comprimidos(CARPETA_ORIGEN)
    print(f"Comprimidos a procesar: {len(pendientes)} "
          f"(los volúmenes multiparte cuentan como uno solo)\n")

    extraidos = omitidos = fallidos = 0
    for i, (archivo, destino) in enumerate(pendientes, 1):
        if ya_extraido(destino):
            omitidos += 1
            continue

        os.makedirs(destino, exist_ok=True)
        cmd = comando_extraccion(archivo, destino, herramientas)
        if cmd is None:
            print(f"[{i}/{len(pendientes)}] sin herramienta para "
                  f"{os.path.basename(archivo)}")
            fallidos += 1
            continue

        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0:
            extraidos += 1
            print(f"[{i}/{len(pendientes)}] {os.path.basename(archivo)}")
        else:
            fallidos += 1
            salida = (r.stderr or r.stdout or "").strip().splitlines()
            detalle = salida[-1] if salida else f"código {r.returncode}"
            print(f"[{i}/{len(pendientes)}] FALLO {os.path.basename(archivo)}: "
                  f"{detalle}")

    print(f"\nExtraídos: {extraidos} | ya estaban: {omitidos} | "
          f"fallidos: {fallidos}")


if __name__ == "__main__":
    main()
