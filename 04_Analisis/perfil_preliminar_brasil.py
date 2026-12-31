#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Perfil preliminar del flujo de exportación Chile -> Brasil a partir de las
salidas de 03_Scripts/estructurar_dus.py.

No es la capa de análisis del proyecto: es el inventario de lo que el dato
permite responder, y de lo que no. Escribe un informe markdown en 04_Analisis/.

Uso:
    python3 04_Analisis/perfil_preliminar_brasil.py
"""

from __future__ import annotations

import csv
import statistics
from collections import Counter, defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
RESUMEN = RAIZ / "02_Datos" / "processed" / "dus_chile_brasil_resumen.csv"
ITEMS = RAIZ / "02_Datos" / "processed" / "dus_chile_brasil_items.csv"
SALIDA = RAIZ / "04_Analisis" / "perfil_preliminar_brasil.md"

csv.field_size_limit(10_000_000)


def f(x: str) -> float:
    try:
        return float(x) if x else 0.0
    except ValueError:
        return 0.0


def tabla(titulo, cabeceras, filas):
    out = [f"### {titulo}", "", "| " + " | ".join(cabeceras) + " |",
           "|" + "|".join(["---"] * len(cabeceras)) + "|"]
    for fila in filas:
        out.append("| " + " | ".join(str(c) for c in fila) + " |")
    out.append("")
    return out


def main():
    if not RESUMEN.exists():
        raise SystemExit(f"Falta {RESUMEN}. Correr antes 03_Scripts/estructurar_dus.py")

    mes = defaultdict(Counter)
    via = Counter(); via_fob = Counter(); via_peso = Counter()
    carga = Counter(); carga_fob = Counter()
    naves = Counter(); transportistas = Counter(); scac_sin_mapear = Counter()
    formato = Counter()
    ruta = Counter(); ruta_fob = Counter()
    region = Counter()
    lead = []
    flete = defaultdict(lambda: {"n": 0, "flete": 0.0, "peso": 0.0, "fob": 0.0, "tasas": []})
    con_flete = 0
    sin_doc = 0; sin_bultos = 0; total_dus = 0
    contenedores = set(); filas_bulto = 0

    with open(RESUMEN, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            total_dus += 1
            m = r["_periodo"]
            fob = f(r["totalvalorfob"]); peso = f(r["pesobrutototal"])
            mes[m]["dus"] += 1; mes[m]["fob"] += fob; mes[m]["peso"] += peso

            v = r["_via_transporte_glosa"]
            via[v] += 1; via_fob[v] += fob; via_peso[v] += peso
            c = r["_tipo_carga_glosa"]
            carga[c] += 1; carga_fob[c] += fob

            for n in filter(None, r["_naves"].split(" ; ")):
                naves[n] += 1
            for t in filter(None, r["_transportistas"].split(" ; ")):
                transportistas[t] += 1
            mapeados = set(filter(None, r["_transportistas"].split(" ; ")))
            for s in filter(None, r["_scacs"].split(" ; ")):
                formato[s] += 1
            if not mapeados:
                for s in filter(None, r["_scacs"].split(" ; ")):
                    scac_sin_mapear[s] += 1

            fl = f(r["valorflete"])
            if fl > 0:
                flete[v]["n"] += 1
                flete[v]["flete"] += fl
                flete[v]["peso"] += peso
                flete[v]["fob"] += fob
                if peso > 0:
                    flete[v]["tasas"].append(fl / peso * 1000)   # US$ por tonelada
            con_flete += 1 if fl > 0 else 0

            par = (r["glosapuertoemb"].strip() or "(sin puerto)",
                   r["glosapuertodesemb"].strip() or "(sin puerto)")
            ruta[par] += 1; ruta_fob[par] += fob
            region[r["regionorigen"]] += 1

            if r["_dias_hasta_doc"]:
                d = int(r["_dias_hasta_doc"])
                if -60 <= d <= 365:            # se excluyen valores atípicos
                    lead.append(d)
            if r["_tiene_doc_transporte"] != "1":
                sin_doc += 1
            if r["_tiene_bultos"] != "1":
                sin_bultos += 1
            filas_bulto += int(r["_n_filas_bulto"] or 0)
            for k in filter(None, r["_contenedores"].split(" ; ")):
                contenedores.add(k)

    hs6 = Counter(); hs6_desc = {}; acuerdo = Counter(); acuerdo_fob = Counter()
    exportadores = Counter(); items_tot = 0
    with open(ITEMS, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            items_tot += 1
            fob = f(r["fobus"])
            hs6[r["_hs6"]] += fob
            hs6_desc.setdefault(r["_hs6"], r["_descripcion_mercancia"][:44])
            a = r["_acuerdo_comercial"].strip() or "(sin declarar)"
            acuerdo[a] += 1; acuerdo_fob[a] += fob
            exportadores[r["nro_exportador"]] += fob

    fob_tot = sum(mes[m]["fob"] for m in mes)
    peso_tot = sum(mes[m]["peso"] for m in mes)
    periodos = sorted(mes)

    L = [
        "# Perfil preliminar — exportaciones de Chile a Brasil",
        "",
        f"Fuente: registros DUS del Servicio Nacional de Aduanas, "
        f"{periodos[0]} a {periodos[-1]}. "
        f"{total_dus:,} declaraciones y {items_tot:,} ítems.",
        "",
        "Generado por `04_Analisis/perfil_preliminar_brasil.py`. Cifras preliminares: "
        "**no reconciliadas** con la estadística oficial (ver ficha CL-01).",
        "",
    ]

    L += tabla("Evolución mensual",
               ["Periodo", "DUS", "FOB US$", "Peso bruto (t)", "US$/kg"],
               [[m, f"{mes[m]['dus']:,}", f"{mes[m]['fob']:,.0f}",
                 f"{mes[m]['peso'] / 1000:,.0f}",
                 f"{mes[m]['fob'] / mes[m]['peso']:.2f}" if mes[m]["peso"] else "-"]
                for m in periodos]
               + [["**Total**", f"**{total_dus:,}**", f"**{fob_tot:,.0f}**",
                   f"**{peso_tot / 1000:,.0f}**",
                   f"**{fob_tot / peso_tot:.2f}**" if peso_tot else "-"]])

    L += tabla("Vía de transporte",
               ["Vía", "DUS", "% DUS", "FOB US$", "% FOB", "Peso (t)"],
               [[v, f"{n:,}", f"{100 * n / total_dus:.1f}%", f"{via_fob[v]:,.0f}",
                 f"{100 * via_fob[v] / fob_tot:.1f}%", f"{via_peso[v] / 1000:,.0f}"]
                for v, n in via.most_common()])

    L += tabla("Tipo de carga",
               ["Tipo", "DUS", "FOB US$", "% FOB"],
               [[c, f"{n:,}", f"{carga_fob[c]:,.0f}", f"{100 * carga_fob[c] / fob_tot:.1f}%"]
                for c, n in carga.most_common()])

    if flete:
        L += tabla(
            "Costo de flete declarado, por vía "
            f"(informado en {100 * con_flete / total_dus:.1f}% de los DUS)",
            ["Vía", "DUS", "Flete US$", "US$/t medio", "US$/t mediana", "Flete / FOB"],
            [[v, f"{a['n']:,}", f"{a['flete']:,.0f}",
              f"{a['flete'] / a['peso'] * 1000:,.1f}" if a["peso"] else "-",
              f"{statistics.median(a['tasas']):,.1f}" if a["tasas"] else "-",
              f"{100 * a['flete'] / a['fob']:.1f}%" if a["fob"] else "-"]
             for v, a in sorted(flete.items(), key=lambda x: -x[1]["flete"])])
        L += ["El flete declarado en el DUS es el que el exportador informa a Aduanas; "
              "no es una tarifa de mercado ni cubre el trayecto puerta a puerta. Sirve "
              "para comparar órdenes de magnitud entre modos, no como precio de referencia.",
              ""]

    L += tabla("Rutas más frecuentes (puerto de embarque → desembarque)",
               ["Embarque", "Desembarque", "DUS", "FOB US$"],
               [[a, b, f"{n:,}", f"{ruta_fob[(a, b)]:,.0f}"]
                for (a, b), n in ruta.most_common(15)])

    L += tabla("Partidas HS6 por valor",
               ["HS6", "FOB US$", "% FOB", "Descripción declarada (ejemplo)"],
               [[k, f"{v:,.0f}", f"{100 * v / fob_tot:.1f}%", hs6_desc.get(k, "")]
                for k, v in hs6.most_common(15)])

    L += tabla("Acuerdo comercial invocado (observación 68 del ítem)",
               ["Glosa", "Ítems", "FOB US$", "% FOB"],
               [[a, f"{n:,}", f"{acuerdo_fob[a]:,.0f}",
                 f"{100 * acuerdo_fob[a] / fob_tot:.1f}%"]
                for a, n in acuerdo.most_common(10)])

    L += tabla("Naves y aerolíneas más recurrentes",
               ["Nave / operador", "DUS"],
               [[n, f"{c:,}"] for n, c in naves.most_common(15)])

    L += tabla("Transportista identificado por el prefijo SCAC del documento de transporte",
               ["Transportista", "DUS"],
               [[t, f"{c:,}"] for t, c in transportistas.most_common(12)])

    if scac_sin_mapear:
        L += tabla("Prefijos SCAC aún sin mapear a transportista",
                   ["SCAC", "DUS"],
                   [[s, f"{c:,}"] for s, c in scac_sin_mapear.most_common(15)])

    if lead:
        lead.sort()
        L += [
            "### Días entre la fecha del documento de transporte y la aceptación del DUS",
            "",
            f"n = {len(lead):,} declaraciones (excluidos atípicos fuera de -60..365 días). "
            f"p25 = {lead[len(lead) // 4]} · mediana = {statistics.median(lead):.0f} · "
            f"p75 = {lead[3 * len(lead) // 4]} · p90 = {lead[int(0.9 * len(lead))]} días.",
            "",
            "El documento de transporte es **anterior** a la aceptación del DUS en la "
            "mayoría de los casos, lo que indica que `FECHAACEPT` no marca el embarque. "
            "Pendiente confirmar a qué hito del trámite corresponde antes de usarla como "
            "fecha de referencia temporal.",
            "",
        ]

    L += [
        "### Cobertura y límites del dato",
        "",
        f"- Documento de transporte presente en "
        f"**{100 * (total_dus - sin_doc) / total_dus:.1f}%** de los DUS.",
        f"- Bultos presentes en **{100 * (total_dus - sin_bultos) / total_dus:.1f}%** "
        f"({filas_bulto:,} filas de bulto).",
        f"- Números de contenedor ISO 6346 detectados en `IDENTIFICACIONBULTO`: "
        f"**{len(contenedores):,}** sobre {filas_bulto:,} filas de bulto. El campo es texto "
        "libre de marcas y no un registro de contenedores: **no sirve para estimar TEU**.",
        "- El campo `NOMBRENAVE` solo es una nave real en la vía marítima. En aérea trae la "
        "aerolínea o el vuelo, y en terrestre reutiliza el campo con patentes, empresas o "
        "fechas: no debe leerse como nave.",
        "",
    ]

    SALIDA.write_text("\n".join(L), encoding="utf-8")
    print(f"Informe escrito en {SALIDA.relative_to(RAIZ)}")
    print(f"  {total_dus:,} DUS | {items_tot:,} ítems | FOB US$ {fob_tot:,.0f}")


if __name__ == "__main__":
    main()
