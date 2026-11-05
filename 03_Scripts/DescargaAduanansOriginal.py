#!/usr/bin/env python3
  # -*- coding: utf-8 -*-
  """
  Descarga todos los registros de comercio exterior del Servicio Nacional de
  Aduanas publicados en datos.gob.cl y los organiza en:

      02_Datos/raw/SerNacAdu_Exportaciones<AÑO>/
      02_Datos/raw/SerNacAdu_Importaciones<AÑO>/
      02_Datos/raw/SerNacAdu_Otros/

  Es reanudable: omite los archivos ya presentes cuyo tamaño coincide con el
  declarado por el portal, así que se puede volver a ejecutar sin re-descargar.

  Uso:
      python3 03_Scripts/descargar_aduanas.py
  """

  from __future__ import annotations

  import json
  import re
  import sys
  import time
  import urllib.error
  import urllib.parse
  import urllib.request
  from pathlib import Path

  RAIZ = Path(__file__).resolve().parents[1]
  DESTINO = RAIZ / "02_Datos" / "raw"
  REGISTRO = DESTINO / "_descarga_aduanas.log"

  API = "https://datos.gob.cl/api/3/action/package_search"
  ORG = "servicio_nacional_de_aduanas"
  REINTENTOS = 3
  ESPERA = 5


  def api(url: str) -> dict:
      pedido = urllib.request.Request(url, headers={"User-Agent": "descarga-aduanas/1.0"})
      with urllib.request.urlopen(pedido, timeout=120) as r:
          return json.load(r)


  def catalogo() -> list[dict]:
      """Devuelve los datasets de Aduanas, paginando hasta agotarlos."""
      datasets, inicio = [], 0
      while True:
          url = f"{API}?q=organization:{ORG}&rows=100&start={inicio}"
          d = api(url)["result"]
          datasets.extend(d["results"])
          inicio += len(d["results"])
          if inicio >= d["count"] or not d["results"]:
              break
      return datasets


  def carpeta(titulo: str) -> str:
      """Deriva el nombre de carpeta según la convención del proyecto."""
      anio = re.search(r"(20\d\d)", titulo)
      if "xporta" in titulo:
          tipo = "Exportaciones"
      elif "mporta" in titulo:
          tipo = "Importaciones"
      else:
          return "SerNacAdu_Otros"
      return f"SerNacAdu_{tipo}{anio.group(1)}" if anio else "SerNacAdu_Otros"


  def nombre_archivo(recurso: dict) -> str:
      ruta = urllib.parse.urlparse(recurso["url"]).path
      base = urllib.parse.unquote(Path(ruta).name)
      if not base:
          base = re.sub(r"[^\w.-]+", "-", recurso.get("name") or recurso["id"])
      return base


  def descargar(url: str, destino: Path) -> int:
      parcial = destino.with_suffix(destino.suffix + ".parcial")
      pedido = urllib.request.Request(url, headers={"User-Agent": "descarga-aduanas/1.0"})
      with urllib.request.urlopen(pedido, timeout=300) as r, open(parcial, "wb") as f:
          while True:
              bloque = r.read(1 << 20)
              if not bloque:
                  break
              f.write(bloque)
      parcial.replace(destino)
      return destino.stat().st_size


  def main():
      DESTINO.mkdir(parents=True, exist_ok=True)
      print("Consultando el catálogo de datos.gob.cl ...")
      datasets = catalogo()

      tareas = []
      for p in datasets:
          dir_destino = DESTINO / carpeta(p["title"])
          for r in p["resources"]:
              if not r.get("url"):
                  continue
              tareas.append((dir_destino, nombre_archivo(r), r["url"],
                             int(r.get("size") or 0)))

      total_bytes = sum(t[3] for t in tareas)
      print(f"{len(datasets)} datasets | {len(tareas)} archivos | "
            f"{total_bytes / 1e9:.2f} GB declarados\n")

      bajados = omitidos = fallidos = 0
      bytes_bajados = 0
      inicio = time.time()

      with open(REGISTRO, "a", encoding="utf-8") as log:
          log.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
          for i, (dir_destino, nombre, url, tam) in enumerate(tareas, 1):
              dir_destino.mkdir(parents=True, exist_ok=True)
              ruta = dir_destino / nombre

              if ruta.exists() and (tam == 0 or ruta.stat().st_size == tam):
                  omitidos += 1
                  continue

              for intento in range(1, REINTENTOS + 1):
                  try:
                      n = descargar(url, ruta)
                      bajados += 1
                      bytes_bajados += n
                      log.write(f"OK\t{dir_destino.name}/{nombre}\t{n}\n")
                      print(f"[{i}/{len(tareas)}] {dir_destino.name}/{nombre}  "
                            f"{n / 1e6:.1f} MB")
                      break
                  except (urllib.error.URLError, OSError, TimeoutError) as e:
                      if intento == REINTENTOS:
                          fallidos += 1
                          log.write(f"ERROR\t{dir_destino.name}/{nombre}\t{e}\n")
                          print(f"[{i}/{len(tareas)}] FALLO {nombre}: {e}",
                                file=sys.stderr)
                      else:
                          time.sleep(ESPERA * intento)
              log.flush()

      minutos = (time.time() - inicio) / 60
      print(f"\nDescargados {bajados} | omitidos {omitidos} | fallidos {fallidos}")
      print(f"{bytes_bajados / 1e9:.2f} GB en {minutos:.1f} min")
      print(f"Registro: {REGISTRO.relative_to(RAIZ)}")


  if __name__ == "__main__":
      main()
  EOF
  echo "escrito"; /home/benja/.venv/bin/python -c "import ast,sys; ast.parse(open('/home/benja/Archivo.Personal/03_Proyectos/Actividades_Proyectos/Chile-Brasil_LogisticaYComercio/03_Scripts/descargar_aduanas.py').read()); print('sintaxis OK')")
escrito
sintaxis OK