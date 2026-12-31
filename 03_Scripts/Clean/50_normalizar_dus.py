#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
LIMPIEZA - DUS: archivo principal de EXPORTACIONES (84 columnas en origen)
===============================================================================
Layout estable 2003-2026. Grano: un registro por ítem de mercancía, con los
campos de cabecera repetidos en cada ítem.

SELECCIÓN DE CAMPOS
    Se leen 42 de las 84 columnas del origen. El criterio es la clasificación
    de relevancia de 01_Fuentes/catalogo_campos_DUS_DIN.md: entran los campos
    "Alta" y los "Media" sin los cuales otro campo quedaría inutilizable
    (p. ej. unidad_medida, sin la que 'cantidad' no se puede interpretar).
    Cada campo lleva abajo su clasificación y la pregunta de negocio que
    responde. Los 42 campos restantes -cuotas de pago diferido, cuentas de
    impuestos, RUTs, metadatos de formulario- quedan intactos en 02_Datos/raw.

    P1 magnitud y evolución · P2 modos y rutas · P3 tiempos y costos
    P4 acuerdos comerciales · P5 corredor bioceánico · P6 sectores y productos
    P8 estacionalidad

Salida: 02_Datos/processed/ServNacAduan/Export/<año>/
Uso:    python3 03_Scripts/Clean/50_normalizar_dus.py [--anio 2026] [--rehacer]
===============================================================================
"""
import comun

# Mapa de campos de entrada: cada clave es el nombre normalizado y cada valor
# es el índice 0-based de la columna correspondiente en el archivo DUS.
# Solo se conservan las columnas necesarias para el análisis posterior.
# Índices 0-based del layout DUS, validados contra datos reales.
#                        idx   relevancia   pregunta
CAMPOS = {
    "fecha_aceptacion":    0,   # Alta       P1, P8
    "id_declaracion":      1,   # Alta       clave de unión con bultos y docs
    "aduana":              2,   # Media      P3  punto de tramitación
    "tipo_operacion":      3,   # Media      P1  separa exportación definitiva
    "operador_id":         5,   # Alta       P1, P6  correlativo anonimizado
    "comuna_operador":     7,   # Media      P6  origen fino del exportador
    "puerto_embarque":    12,   # Alta       P2, P5
    "puerto_emb_glosa":   13,   # Alta       P2  única forma de decodificar
    "region_origen":      14,   # Alta       P1, P5
    "tipo_carga":         15,   # Alta       P2  frigorizada, granel, general
    "via_transporte":     16,   # Alta       P2  campo central del estudio
    "puerto_desembarque": 17,   # Alta       P2, P5
    "puerto_des_glosa":   18,   # Alta       P2
    "pais_contraparte":   19,   # Alta       P1  Brasil = 220
    "pais_glosa":         20,   # Alta       P1
    "cia_transporte":     21,   # Alta       P2
    "total_items":        43,   # Alta       control de grano cabecera/ítem
    "total_bultos":       44,   # Alta       P2
    "peso_bruto_total":   45,   # Alta       P1
    "valor_fob_total":    46,   # Alta       P1  usar deduplicado por DUS
    "valor_flete":        47,   # Alta       P3  único proxy de costo logístico
    "valor_seguro":       49,   # Media      P3  informado en ~15% de los casos
    "valor_cif_total":    51,   # Media      P3  bajo en exportaciones (son FOB)
    "numero_item":        61,   # Alta       clave de ítem
    # Descripción de la mercancía: repartida entre NOMBRE y seis atributos.
    # Sin los atributos la descripción queda truncada (ver consolidar_descripcion).
    "nombre":             62,   # Alta       P6
    "atributo1":          63,   # Alta       P6
    "atributo2":          64,   # Alta       P6
    "atributo3":          65,   # Media      P6
    "atributo4":          66,   # Media      P6
    "atributo5":          67,   # Baja       P6  cobertura baja
    "atributo6":          68,   # Baja       P6
    "arancel":            69,   # Alta       P1, P6  su HS6 es el pivote con la NCM
    "unidad_medida":      70,   # Media      necesario para interpretar cantidad
    "cantidad":           71,   # Alta       P1
    "valor_item":         73,   # Alta       P1  base correcta para sumar valor
    "peso_item":          83,   # Alta       P1
    # Acuerdo comercial: no es un campo fijo, va en una de las tres tripletas
    # codigo/valor/glosa bajo el código 68. Se leen las tres y se consumen.
    "obs1_codigo":        74,   # Alta       P4
    "obs1_glosa":         76,   # Alta       P4
    "obs2_codigo":        77,   # Alta       P4
    "obs2_glosa":         79,   # Alta       P4
    "obs3_codigo":        80,   # Alta       P4
    "obs3_glosa":         82,   # Alta       P4
}

ATRIBUTOS = ["atributo1", "atributo2", "atributo3",
             "atributo4", "atributo5", "atributo6"]

# Orden final de las columnas. `comun.ejecutar` usa este listado para construir
# la salida procesada con un esquema estable, aunque cambie el orden de origen.
ESQUEMA = [
    "proceso", "anio", "mes", "periodo",
    "fecha_aceptacion", "id_declaracion", "numero_item",
    "aduana", "tipo_operacion", "operador_id", "comuna_operador",
    "region_origen", "pais_contraparte", "pais_glosa",
    "via_transporte", "tipo_carga",
    "puerto_embarque", "puerto_emb_glosa",
    "puerto_desembarque", "puerto_des_glosa", "cia_transporte",
    "total_items", "total_bultos", "peso_bruto_total",
    "valor_fob_total", "valor_flete", "valor_seguro", "valor_cif_total",
    "codigo_producto", "descripcion",
    "arancel", "hs2", "hs4", "hs6",
    "unidad_medida", "cantidad", "valor_item", "peso_item",
    "acuerdo_comercial", "base_valoracion",
    "layout_columnas", "archivo_origen",
]


def post(df, info, ancho):
    """Calcula campos derivados específicos de las declaraciones DUS.

    Se ejecuta después de que `comun.ejecutar` haya leído, seleccionado y
    normalizado las columnas definidas en CAMPOS.
    """
    # Acuerdo comercial: buscar el código 68 en las tres tripletas.
    acuerdo = None
    # El código puede aparecer en cualquiera de las tres observaciones.
    # Se conserva la glosa asociada a la primera coincidencia por fila.
    for n in (1, 2, 3):
        cod, glosa = f"obs{n}_codigo", f"obs{n}_glosa"
        if cod not in df.columns:
            continue
        es68 = df[cod].astype(str).str.strip().str.lstrip("0") == "68"
        parcial = df[glosa].where(es68)
        acuerdo = parcial if acuerdo is None else acuerdo.fillna(parcial)
    df["acuerdo_comercial"] = acuerdo
    # Las columnas auxiliares de observaciones ya fueron consumidas y no deben
    # llegar al esquema final.
    df = df.drop(columns=[c for c in df.columns if c.startswith("obs")])

    # Une NOMBRE y los seis atributos en una descripción textual completa.
    df = comun.consolidar_descripcion(df, "nombre", ATRIBUTOS)

    # Las exportaciones se declaran FOB; las importaciones CIF. Se deja
    # explícito para no sumar ambas bases sin querer.
    df["base_valoracion"] = "FOB"
    return comun.derivar_hs(df)


if __name__ == "__main__":
    # Configuración del pipeline genérico de `comun`:
    # - `tipo` y `carpeta`: identifican la fuente y el destino.
    # - `acepta`: rechaza archivos cuyo layout no tenga exactamente 84 campos.
    # - `campos` y `esquema`: selección y orden de la salida.
    # - `post`: transformaciones específicas de este archivo.
    # - `fechas` y `numeros`: columnas que deben tiparse/normalizarse.
    comun.ejecutar({
        "tipo": "dus", "carpeta": "Export", "sufijo": "",
        "proceso": "exportacion",
        "acepta": lambda ancho: ancho == 84,
        "campos": CAMPOS, "esquema": ESQUEMA, "post": post,
        "fechas": ["fecha_aceptacion"],
        "numeros": ["total_items", "total_bultos", "peso_bruto_total",
                    "valor_fob_total", "valor_flete", "valor_seguro",
                    "valor_cif_total", "cantidad", "valor_item", "peso_item"],
    })
