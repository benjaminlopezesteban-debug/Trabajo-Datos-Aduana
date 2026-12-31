# CL-01 — Servicio Nacional de Aduanas: registros DUS / DIN

**Estado:** Validada para ambos flujos, con los tres archivos mensuales conciliados.
**Cobertura local:** 2003–2026 descargado y extraído (1.141 archivos `.txt`).
**Verificado el:** 2026-08-27
**Licencia:** Creative Commons Attribution (datos.gob.cl)

**Documentos relacionados**
- `01_Fuentes/catalogo_campos_DUS_DIN.md` — los 262 campos de origen clasificados por relevancia
- `00_Gestion/Notas_Datos_estructurado.md` — notas de trabajo, fricciones y aprendizajes metodológicos
- `03_Scripts/README.md` — documentación técnica del flujo de extracción, limpieza y carga

Las secciones §8 (catálogo de problemas) y §12 (clasificación estadística de las
variables) son el insumo directo del documento de requerimientos y del contrato
de datos.

---

## 1. Qué entrega la fuente

Microdato aduanero **a nivel de ítem de declaración**, mensual. Aduanas publica
**tres archivos por mes y por flujo**, no uno:

| Archivo | Grano | Campos | Filas ene–jun 2026 |
|---|---|---|---|
| `exportaciones-<mes>-<año>` | cabecera DUS + ítem | 84 | 615.815 |
| `…-bultos` | bulto | 6 | 285.747 |
| `…-documentos-de-transporte` | documento de transporte | 7 | 321.956 |

Los tres se enlazan por **`NUMEROIDENT` + `FECHAACEPT`**.

En el semestre descargado: **305.297 DUS** y 615.801 ítems válidos para todos los destinos;
**17.364 DUS y 36.972 ítems con destino Brasil**.

---

## 2. Trampa detectada en la publicación

En datos.gob.cl, el recurso **"Metadata Exportaciones"** del dataset
`registro-de-exportacion-2026` **contiene el layout de importaciones (DIN)**, no el de
exportaciones. Verificado por MD5: es byte a byte el mismo archivo que la metadata del
dataset de importaciones (`1805eee2c619d2c7ff448b69fd4cb4e4`). El error se repite en los
datasets 2024 y 2025.

**El layout correcto de los tres archivos** está en el *Diccionario de Datos para Datos
Abiertos Aduana v2.0* (`campos-de-dus-y-din-para-archivos-de-datos-abiertos-v2.0.xlsx`,
dataset `diccionario-de-datos-para-datos-abiertos-aduana`), hoja `titulos`, bloques
`DUS`, `DUS BULTOS` y `DUS DOC TRANSP`.

Copia local en `02_Datos/external/aduanas/`; layout extraído a `layout_dus.json`. Validado
contra los datos: **84 / 6 / 7 campos en el diccionario = 84 / 6 / 7 en los archivos**, y
todos los valores son semánticamente coherentes campo a campo.

---

## 3. Formato real de los archivos

Pese a la extensión (`.xls` o `.txt`), **son texto plano**:

- Delimitador `;` · sin encabezado · codificación **ISO-8859-1** · fin de línea CRLF
- Campos rellenados con espacios a la derecha (ancho fijo): hay que hacer `strip`
- ~124.000 ítems en enero (57 MB). Abrirlos con Excel o LibreOffice es inviable a partir del
  segundo año: supera el límite de 1.048.576 filas y corrompe códigos con ceros a la izquierda

---

## 4. Estructura lógica

### 4.1 Archivo principal: dos niveles en una fila

| Campos | Nivel | Enero 2026 |
|---|---|---|
| 1–61 | Cabecera del DUS | 62.113 declaraciones |
| 62–84 | Ítem de mercancía | 124.062 ítems |

Los campos de cabecera **se repiten en cada ítem**.

> **Regla:** nunca sumar `TOTALVALORFOB` sobre el archivo plano — infla el total
> aproximadamente al doble. Para valor se suma `FOBUS` (nivel ítem) o `TOTALVALORFOB`
> deduplicado por `NUMEROIDENT` + `FECHAACEPT`. Ambas vías coinciden dentro de 0,005 %.

### 4.2 Bultos (6 campos)

`NUMEROIDENT · FECHAACEPT · NUMEROBULTO · TIPOBULTO · CANTIDADBULTO · IDENTIFICACIONBULTO`

Cobertura: **96,0 %** de los DUS a Brasil. El 4 % restante son operaciones sin bulto
(existe la observación de ítem código 94, "operación sin bulto"). Cero filas malformadas.

### 4.3 Documentos de transporte (7 campos)

`NUMEROIDENT · FECHAACEPT · NSECDOCTRANSP · NUMERODOCTRANSP · FECHADOCTRANSP · NOMBRENAVE · NUMEROVIAJE`

Cobertura: **99,9 %** de los DUS a Brasil. 114 filas malformadas en el semestre (0,04 %).
Un DUS puede tener varios documentos: 97 % tiene uno, el resto hasta cinco (consolidados
y parcialidades).

---

## 5. Cómo trabajar con los datos logísticos

### 5.1 `NOMBRENAVE` significa cosas distintas según la vía

Es el punto más delicado de todo el conjunto. El campo se reutiliza:

| Vía | Qué trae realmente | ¿Usable como nave? |
|---|---|---|
| 1 Marítima | Nombre real de la nave (`MAERSK REDWOOD`, `DUSSELDORF EXPRESS`) + `NUMEROVIAJE` | Sí |
| 4 Aéreo · 11 Courier | Aerolínea (`LATAM AIRLINES`, `TURKISH AIRLINES`) o número de vuelo (`LA706`) | Como operador, no como nave |
| 7 Terrestre | Patente, empresa o fecha (`T04/12/2025`, `DECRE S.A.`) — informado en solo 3 % de los casos | **No** |

**Filtrar siempre por `VIATRANSPORTE = 1` antes de analizar naves.**

### 5.2 El prefijo del documento de transporte identifica al transportista

Las cuatro primeras letras del `NUMERODOCTRANSP` son el código **SCAC** del transportista.
El resto del número no empieza necesariamente con dígito, así que el patrón correcto es
`^[A-Z]{4}[A-Z0-9]{5,}$` y no `^[A-Z]{4}\d`:

| Formato | Ejemplo | Transportista |
|---|---|---|
| `AAAA999999999` | `MAEU262556292` | Maersk |
| `AAAAAA999999` | `MEDUFP588496` | MSC |
| `AAAAAAA999999999` | `HLCUSCL251226665` | Hapag-Lloyd |
| `AAAAAAAA99999999` | `ONEYSCLF34446700` | ONE |
| `999-99999999` | `045-21062296` | Guía aérea IATA (045 = prefijo de aerolínea) |

Cobertura en las operaciones marítimas a Brasil: **75 % con SCAC identificable**; el 25 %
restante son conocimientos de embarque de operadores logísticos o formatos propios.
En la vía terrestre el número no sigue ningún estándar (100 % "otro").

### 5.3 Los contenedores NO se pueden contar

`IDENTIFICACIONBULTO` es un campo de **texto libre de marcas** (`ROTULADO`, `S/M`,
`AQUACHILE`, `TOYOTA`), no un registro de contenedores. Buscando el patrón ISO 6346
(`[A-Z]{3}[UJZ]\d{7}`) aparecen apenas **6 números de contenedor sobre 16.842 filas de
bulto** de operaciones a Brasil.

**No se puede estimar TEU con este conjunto de datos.** La vía alternativa sería el código
`TIPOBULTO` — los tipos 73, 74 y 78 tienen cantidades promedio de 3–4 por declaración,
compatibles con contenedores, frente a los tipos 22 y 40 que promedian cientos o miles
(cajas) — pero falta la tabla oficial del **Anexo 51-23** para confirmarlo. Es la pieza
que desbloquearía la medición de contenerización.

### 5.4 `FECHAACEPT` no es la fecha de embarque

El documento de transporte es **anterior** a la aceptación del DUS: mediana de **14 días**
(p25 = 9, p75 = 22, p90 = 34; n = 17.314, excluidos atípicos). Es consistente con que
`FECHAACEPT` corresponda a la legalización del DUS, posterior al embarque, pero **falta
confirmarlo** antes de usarla como eje temporal. Para fechar el movimiento físico,
`FECHADOCTRANSP` es la mejor aproximación disponible.

---

## 6. Campos clave para el proyecto

| Campo | Uso |
|---|---|
| `PAISDESTINO` = **220** | Brasil (Argentina = 224, país de tránsito terrestre) |
| `VIATRANSPORTE` | Anexo 51-13 (ver §7) |
| `TIPOCARGA` | Anexo 51-12: F frigorizada, R general, G granel sólido, L granel líquido, O electricidad, S servicios |
| `PUERTOEMB` / `PUERTODESEMB` + glosas | Ruta efectiva; incluye pasos fronterizos |
| `REGIONORIGEN` | Región chilena de origen de la carga |
| `CODIGOARANCEL` (8 díg.) | HS6 = pivote de homologación con la NCM brasileña |
| `CODIGOOBSERVACION1-3` = **68** | **Acuerdo comercial invocado** (`ACEM` = ACE Mercosur) |
| `FOBUS`, `PESOBRUTOITEM`, `CANTIDADMERCANCIA` | Valor, peso y cantidad por ítem |
| `VALORFLETE` (cabecera) | Costo de flete declarado; informado en 55,6 % de los DUS a Brasil (§10.7) |
| `NOMBRENAVE`, `NUMEROVIAJE`, `NUMERODOCTRANSP` | Capa logística (con las cautelas de §5) |

Las observaciones (campos 75–83) son tres tripletas *código / valor / glosa* cuyo
significado **cambia por fila**; hay que pivotearlas a columna. Códigos observados:
68 acuerdo comercial · 99 unidad declarada · 64/65 variación de precio unitario ·
61 referencia de operación · 58 agente o almacenista · 72 tipo de precio ·
94 operación sin bulto.

---

## 7. Tablas de códigos

**Confirmadas** contra el Compendio de Normas y el esquema `VocabularioAduanas-v1-0.xsd`,
ya incorporadas al script:

- **Vía de transporte** (Anexo 51-13): 01 marítima/fluvial/lacustre · 04 aéreo · 05 postal ·
  06 ferroviario · 07 carretero/terrestre · 08 oleoductos y gasoductos · 09 tendido
  eléctrico · 10 otra · 11 courier/aéreo. En los datos aparece además `0` sin información.
- **Tipo de carga** (Anexo 51-12): F, G, L, O, R, S.

**Pendientes**, con su ubicación probable:

| Tabla | Anexo | Por qué importa |
|---|---|---|
| `TIPOBULTO` | 51-23 | Desbloquea el conteo de contenedores (§5.3) |
| `UNIDADMEDIDA` | 51-10 | Solo se conoce 06 = KN (kilogramo neto) |
| `ADUANA` | 51-1 | Parcial: 03 Arica, 07 Iquique, 14 Antofagasta, 25 Coquimbo, 34 Valparaíso, 48 Metropolitana, 69 Puerto Montt, 92 Punta Arenas |
| `TIPOOPERACION` | — | Distinguir exportación definitiva de otros regímenes (§9) |
| `CLAUSULAVENTA` (Incoterm), `MODALIDADVENTA`, `FORMAPAGO` | 51 | Análisis de condiciones comerciales |

Puerto y país **no requieren tabla**: el archivo trae la glosa, y el script las deriva a
`02_Datos/interim/dim_puerto.csv` y `dim_pais_destino.csv`.

---

## 8. Catálogo de problemas detectados

Consolidado de todo lo encontrado trabajando esta fuente. Cada problema lleva un
identificador para poder referenciarlo desde el documento de requerimientos y el
contrato de datos. La columna "Estado" indica si ya está resuelto en el pipeline
o si sigue condicionando el análisis.

### 8.1 Problemas de publicación de la fuente

| ID | Problema | Evidencia | Estado |
|---|---|---|---|
| P-01 | La metadata publicada en el dataset de **exportaciones** contiene el layout de **importaciones** | Mismo MD5 (`1805eee2c619d2c7ff448b69fd4cb4e4`) que la metadata de importaciones; se repite en 2024 y 2025 | Resuelto: se usa el Diccionario de Datos v2.0 |
| P-02 | La API del portal **no expone los datos**, solo el catálogo | Los 18 recursos mensuales tienen `datastore_active=false`; `datastore_search` responde "Resource not found" | Sin solución: la descarga de archivos es el único camino |
| P-03 | Un archivo **mal etiquetado en origen**: "Documentos de Transporte" de enero 2006 contiene bultos | Tiene 6 columnas con estructura de bultos, no 7 de documento de transporte | Resuelto: el layout se detecta contando columnas, no por el nombre |
| P-04 | **Nombres de archivo inconsistentes** entre años para el mismo contenido | `Documentos de Transporte`, `Dtran`, `doctran`, `EXPO BUL`, `Info_dus_doctran_ext_YYYYMM` | Resuelto: el nombre solo se usa para proceso, año y mes |
| P-05 | **Carpetas sin normalizar** en el árbol de descarga | Un rango como `Exportaciones2003-2026` hacía que todo archivo bajo ella se fechara como 2003 | Resuelto: se eliminan los rangos antes de deducir el año |
| P-06 | Sin descompresor de RAR disponible por defecto | Ubuntu 24.04: `p7zip-full` y `p7zip-rar` son paquetes transicionales vacíos; el correcto es `7zip unrar` | Resuelto |
| P-07 | Volúmenes **multiparte** en la mayoría de los meses | `nombre.part01.rar` … `partNN.rar`; 1.964 archivos equivalen a 1.140 extracciones | Resuelto: se invoca solo sobre la `part01` |

### 8.2 Problemas de formato del archivo

| ID | Problema | Evidencia | Estado |
|---|---|---|---|
| P-08 | Los archivos son **texto plano pese a la extensión `.xls`** | `file` los reporta como ASCII/ISO-8859-1; abrirlos con Excel es inviable y corrompe códigos | Resuelto |
| P-09 | **Sin fila de encabezado**: las columnas se identifican por posición | Verificado en los 1.141 archivos | Resuelto: layout desde el diccionario oficial |
| P-10 | El separador es **`;`**, no coma | Confundirlo desplaza todas las columnas y termina en `ParserError` | Resuelto |
| P-11 | Codificación **ISO-8859-1**, no UTF-8 | Con `utf-8` falla al toparse con tildes o "ñ" | Resuelto |
| P-12 | **Comillas dobles sueltas** en las glosas fusionan registros en silencio | Línea 75788 de julio 2003 tiene 5 comillas (impar): el parser sigue a la línea siguiente. Costó **1.173 registros perdidos** en 5 archivos antes de detectarse | Resuelto: `quoting=csv.QUOTE_NONE` |
| P-13 | Los **ceros a la izquierda** se destruyen con inferencia numérica | `03021410` se convierte en `3021410`, invalidando el arancel | Resuelto: `dtype=str` |
| P-14 | **Filas malformadas** por `;` embebido en glosas | 14 sobre 615.815 en el principal (0,002 %); 114 sobre 321.956 en documentos de transporte (0,04 %) | Resuelto: cuarentena con nº de línea, nunca descarte silencioso |
| P-15 | Campos rellenados con **espacios a la derecha** (ancho fijo) | Requiere `strip` en todos los textos | Resuelto |
| P-16 | Fechas nulas codificadas como **`00000000`** | Y hay fechas de documento de transporte con desviaciones de años | Resuelto |
| P-17 | Decimales con **coma** | Requiere conversión antes de operar | Resuelto |

### 8.3 Problemas de estructura y versionado

| ID | Problema | Evidencia | Estado |
|---|---|---|---|
| P-18 | **Dos granos en una sola fila**: los campos de cabecera se repiten en cada ítem | Enero 2026: 124.062 ítems sobre 62.113 declaraciones | Resuelto: sumar `valor_item`, nunca `valor_fob_total` sobre el plano |
| P-19 | El **layout de importaciones no es estable** | 2003-2005 traen 155, 156, 157, 158, 159 o 161 columnas, variando dentro del mismo año. Desde 2006 se estabiliza en 178 | Mitigado: el layout antiguo es un **prefijo** del moderno, verificado campo a campo |
| P-20 | En el layout antiguo, `arancel` y `valor_item` **caen fuera del archivo** | Están en las posiciones 158 y 159; los archivos antiguos llegan hasta 157 | **Abierto**: quedan nulos en 2003-2005 (~37 archivos) |
| P-21 | La **descripción de la mercancía viene partida en siete campos** | `NOMBRE` trae `<código interno>~<texto>` y continúa en `ATRIBUTO1-6`: "MALLAS" era en realidad "MALLAS ACMANET-F DE ACERO 2.45X2.40 PARA USO INDUSTRIAL" | Resuelto: consolidación en un campo `descripcion` |
| P-22 | **Claves huérfanas** en las tablas hijas | 7 en bultos y 7 en documentos de transporte, sin cabecera correspondiente | Documentado: provienen de las filas en cuarentena |

### 8.4 Problemas de significado del dato

| ID | Problema | Evidencia | Estado |
|---|---|---|---|
| P-23 | **`FECHAACEPT` no es la fecha de embarque** | El documento de transporte la precede en 14 días de mediana (p25=9, p75=22, p90=34) | **Abierto**: falta confirmar a qué hito corresponde |
| P-24 | **`NOMBRENAVE` cambia de significado según la vía** | Nave real solo en marítimo; en aéreo trae aerolínea o vuelo; en terrestre patentes, empresas o fechas (informado en 3 % de los casos) | Documentado: filtrar por `via_transporte = 1` |
| P-25 | **Los contenedores no se pueden contar** | `identificacion_bulto` es texto libre de marcas: 6 números ISO 6346 en 16.842 filas | **Abierto**: requiere el Anexo 51-23 |
| P-26 | **Bases de valoración distintas entre flujos** | Exportaciones se declaran FOB, importaciones CIF (incluye flete y seguro) | Mitigado: columna `base_valoracion` |
| P-27 | **El acuerdo comercial no es comparable entre flujos** | En exportaciones es una glosa (`ACEM`, `TLC-CHCHI`) dentro de las tripletas de observación bajo el código 68; en importaciones es un código numérico propio (`500`, `650`) | **Abierto**: falta tabla de equivalencia |
| P-28 | **Cobertura parcial de los campos de costo** | `valor_flete` informado en 55,6 % de los DUS a Brasil; `valor_seguro` en 15,1 %; `valor_cif_total` en 17,0 % | Documentado |
| P-29 | **`cantidad` mezcla tipos de variable** según la unidad declarada | Unidad 6: 35 % de valores con decimales (continua); unidad 10: 0,7 % (discreta); unidad 16: 98,9 % (continua) | **Abierto**: no tratar la columna de forma uniforme |
| P-30 | **Códigos sin tabla de referencia publicada** | `tipo_bulto`, `unidad_medida`, `aduana`, `comuna`, `tipo_operacion`, `clausula_venta`, `modalidad_venta`, `forma_pago`, `moneda` | Parcial: se omiten del análisis para no introducir ruido |
| P-31 | El **total del microdato excede la cifra oficial** | Enero 2026: US$ 13.182 M para todos los destinos, por sobre el orden de magnitud esperado | **Abierto y bloqueante** para cifras publicables (ver §9) |

### 8.5 Problemas de entorno de trabajo

| ID | Problema | Causa | Estado |
|---|---|---|---|
| P-32 | El IDE no reconoce el entorno virtual y las librerías | El intérprete seleccionado no es el del `.venv` del proyecto | Resuelto: activar con `source .venv/bin/activate` |
| P-33 | No existe el comando `python`, solo `python3` | Convención del sistema | Documentado |
| P-34 | Rutas absolutas en los scripts | Dificulta la portabilidad | Documentado: conviene la carpeta de datos en la raíz del proyecto |

## 9. Control pendiente (bloqueante para cifras de titular)

La suma de `FOBUS` de enero 2026 da **US$ 13.182 millones** para el total de exportaciones de
Chile (todos los destinos), por sobre el orden de magnitud de la cifra oficial mensual. Antes
de usar el microdato para cifras publicables hay que **reconciliar contra la estadística
oficial** (Banco Central / Aduanas) y resolver el tratamiento de:

- `TIPOOPERACION`: 200 (US$ 11.996 M) · 202 (US$ 633 M) · 211 (US$ 550 M) · 210 (US$ 2 M) —
  falta la tabla de códigos para saber cuáles son exportación definitiva
- parcialidades (`NUMEROPARCIALIDAD` / `TOTALPARCIALES`)
- DUS aceptados vs. legalizados (§5.4)

---

## 10. Qué información permite extraer (preliminar)

Perfil completo en `04_Analisis/perfil_preliminar_brasil.md`, reproducible con
`04_Analisis/perfil_preliminar_brasil.py`. Sobre enero–junio 2026, US$ 2.686 M FOB y
1,47 millones de toneladas hacia Brasil:

**Se puede responder hoy**

1. **Composición y evolución del comercio**: valor, peso y valor unitario por mes, HS2/4/6,
   descripción declarada y exportador anonimizado. Tres partidas concentran el 70 % del
   valor: cátodos de cobre (740311, 47,1 %), salmón atlántico (030214, 17,5 %) y concentrado
   de molibdeno (261310, 5,1 %).
2. **Reparto modal real**, que es el hallazgo estructural: **73,2 % de las declaraciones
   salen por vía terrestre pero solo mueven el 33,2 % del valor**; el 19,0 % marítimo
   concentra el 65,1 % del valor y el 81 % del peso. Confirma con dato el riesgo R-02 de la
   memoria: el comercio con Brasil se resuelve en dos circuitos logísticos distintos.
3. **Rutas y pasos fronterizos**: Los Libertadores → São Paulo (2.256 DUS) es la ruta más
   transitada, seguida de Los Libertadores → São Borja e Itajaí, y Pino Hachado → São Paulo.
   En el circuito marítimo, San Antonio → Santos lidera en frecuencia (928 DUS), pero
   **Antofagasta → Itapoá concentra US$ 454 M en solo 208 declaraciones**: es el corredor del
   cobre y el flujo de mayor valor unitario de toda la relación bilateral.
4. **Uso efectivo de los acuerdos comerciales**: el ACE Mercosur (`ACEM`) se invoca en el
   60 % del valor exportado, pero **el 32,5 % del valor se declara `SIN ACUERDO`**. Contrastar
   qué partidas renuncian a la preferencia y por qué es una línea de análisis directa para el
   cliente.
5. **Estructura de la carga**: 72,4 % del valor es carga general y 23,2 % frigorizada, lo que
   perfila la exigencia de cadena de frío del corredor.
6. **Operadores marítimos**: Maersk (1.293 DUS) y Hapag-Lloyd (1.013) dominan; se identifican
   las naves recurrentes (MALIAKOS, LORI, DUSSELDORF EXPRESS, MAERSK REDWOOD) y su número de
   viaje, base para reconstruir servicios y frecuencias.
7. **Costo de flete declarado**, que resultó mucho más utilizable de lo esperado:
   `VALORFLETE` viene informado en el **55,6 %** de los DUS a Brasil (78,9 % en los
   marítimos), US$ 60,3 M en el semestre. Permite comparar el costo por tonelada entre modos:

   | Vía | US$/t medio | US$/t mediana | Flete / FOB |
   |---|---|---|---|
   | Carretero / terrestre | 232,0 | 217,5 | 5,7 % |
   | Marítima | 21,9 | 36,0 | 1,6 % |
   | Aéreo | 3.096,7 | 4.900,0 | 7,6 % |

   **La ruta terrestre cuesta un orden de magnitud más por tonelada que la marítima.** Es la
   contracara económica del reparto modal del punto 2 y una línea de análisis central para el
   encargo. Advertencia: es el flete que el exportador declara a Aduanas, no una tarifa de
   mercado ni el costo puerta a puerta.
8. **Estacionalidad y concentración**: por mes, región de origen, exportador y comuna.

**No se puede responder con esta fuente**

- **Contenedores y TEU** (§5.3), hasta obtener el Anexo 51-23.
- **Tiempos de tránsito puerta a puerta**: no hay fecha de llegada a destino. Solo se dispone
  de la fecha del documento de transporte y la de aceptación del DUS (§5.4).
- **Costo logístico completo**: el flete cubre solo el 55,6 % de los DUS y `VALORSEGURO` baja
  al 15,1 %; `VALORCIF` solo al 17,0 %, porque el DUS se declara en FOB. Sirve para
  comparar modos, no para costear la cadena completa.
- **El lado brasileño del flujo**: importaciones de Chile desde Brasil requieren el registro
  DIN, aún no descargado, y el espejo brasileño requiere Comex Stat (BR-01).
- **Identidad del exportador**: Aduanas publica un número correlativo anonimizado, no el RUT.

---

## 11. Reproducción

```bash
python3 03_Scripts/estructurar_dus.py            # todos los destinos
python3 03_Scripts/estructurar_dus.py --pais 220 # limita las salidas a Brasil
python3 04_Analisis/perfil_preliminar_brasil.py  # informe preliminar
```

El script lee el layout **desde el diccionario oficial**, no de una constante interna: si
Aduanas cambia la estructura, aborta con un mensaje explícito en vez de desalinear columnas.
Procesa el semestre completo en unos 40 segundos, solo con biblioteca estándar.

**Salidas**

| Archivo | Grano |
|---|---|
| `02_Datos/interim/dus_cabecera__<mes>.csv` | DUS |
| `02_Datos/interim/dus_item__<mes>.csv` | ítem |
| `02_Datos/interim/dus_bulto__<mes>.csv` | bulto |
| `02_Datos/interim/dus_doctransp__<mes>.csv` | documento de transporte |
| `02_Datos/processed/dus_chile_brasil_items.csv` | ítem, destino Brasil, con cabecera arrastrada |
| `02_Datos/processed/dus_chile_brasil_resumen.csv` | DUS a Brasil con naves, transportistas, bultos y contenedores agregados |
| `02_Datos/interim/_calidad_dus.csv` | control de calidad por mes y archivo |
| `02_Datos/interim/dim_puerto.csv`, `dim_pais_destino.csv` | dimensiones derivadas |

---

## 12. Clasificación estadística de las variables

Tipificación de cada campo de la capa procesada, para sustentar el documento de
requerimientos y el contrato de datos. Se indica la escala de medición y, cuando
corresponde, la naturaleza como frecuencia.

### 12.1 Nota sobre frecuencia absoluta y acumulada

Conviene precisar el alcance del término: la frecuencia absoluta y la acumulada
son propiedades de una **distribución construida a partir de una variable**, no
de la variable en sí. Esta fuente publica **microdato de eventos** —una fila por
ítem de una declaración—, no distribuciones, de modo que:

- **Ningún campo del origen es una frecuencia acumulada.** Las acumuladas se
  construyen en la capa de análisis (por ejemplo, valor exportado acumulado del
  año a la fecha, o participación acumulada de partidas en el ranking de Pareto).
- **Sí hay campos que son conteos**, es decir, frecuencias absolutas de unidades
  dentro de una declaración: `total_items`, `total_bultos`, `cantidad_bulto`.
- El resto son **identificadores, clasificadores o magnitudes medidas**, sobre
  los cuales se calcularán frecuencias al agregarlos.

### 12.2 Variables cualitativas

| Campo | Escala | Observación |
|---|---|---|
| `proceso` | Nominal dicotómica | exportación / importación |
| `id_declaracion` | Nominal (identificador) | No admite operaciones aritméticas |
| `aduana` | Nominal | Código sin tabla publicada (P-30) |
| `tipo_operacion` | Nominal | Código sin tabla publicada |
| `operador_id` | Nominal (identificador) | Correlativo anonimizado por Aduanas |
| `comuna_operador` | Nominal | Código territorial |
| `region_origen` | Nominal | Admite lectura **ordinal** si se ordena geográficamente norte-sur |
| `pais_contraparte`, `pais_adquisicion` | Nominal | Brasil = 220, Argentina = 224 |
| `pais_glosa` | Nominal | Etiqueta textual del código anterior |
| `via_transporte` | Nominal | Marítimo, aéreo, terrestre, courier (Anexo 51-13) |
| `tipo_carga` | Nominal | Frigorizada, granel, general, servicios (Anexo 51-12) |
| `transbordo` | Nominal dicotómica | Indicador de transbordo |
| `puerto_embarque`, `puerto_desembarque` | Nominal | Incluye pasos fronterizos |
| `puerto_emb_glosa`, `puerto_des_glosa` | Nominal | Etiquetas de los códigos anteriores |
| `cia_transporte`, `nave` | Nominal | `nave` cambia de significado según la vía (P-24) |
| `doc_transporte`, `viaje` | Nominal (identificador) | |
| `scac` | Nominal | Código del transportista, derivado |
| `formato_documento` | Nominal | Conocimiento de embarque, guía aérea, otro |
| `codigo_producto` | Nominal (identificador) | Código interno del operador, no estandarizado |
| `descripcion` | Nominal (texto libre) | No estructurado; apto para minería de texto |
| `arancel`, `hs2`, `hs4`, `hs6` | **Nominal jerárquica** | El orden numérico no implica magnitud, pero los niveles anidan: hs2 ⊃ hs4 ⊃ hs6 |
| `unidad_medida` | Nominal | Condiciona el tipo de `cantidad` (P-29) |
| `acuerdo_comercial` | Nominal | No comparable entre flujos (P-27) |
| `base_valoracion` | Nominal dicotómica | FOB en exportaciones, CIF en importaciones |
| `tipo_bulto` | Nominal | Código sin tabla publicada |
| `identificacion_bulto` | Nominal (texto libre) | Marcas, no registro de contenedores (P-25) |
| `numero_item`, `numero_bulto`, `secuencia` | **Ordinal** | Correlativos dentro de la declaración |
| `layout_columnas` | Nominal (metadato) | Ancho del layout de origen; permite auditar el periodo |
| `archivo_origen` | Nominal (metadato) | Trazabilidad |

### 12.3 Variables cuantitativas

| Campo | Tipo | Unidad | Frecuencia |
|---|---|---|---|
| `total_items` | **Discreta** | ítems | Absoluta: conteo de ítems de la declaración |
| `total_bultos` | **Discreta** | bultos | Absoluta: conteo de bultos declarados |
| `cantidad_bulto` | **Discreta** | bultos | Absoluta |
| `cantidad` | **Mixta** | según `unidad_medida` | Discreta cuando la unidad es de conteo; continua cuando es de peso o volumen (P-29) |
| `peso_bruto_total` | Continua | kilogramos | No es frecuencia |
| `peso_item` | Continua | kilogramos | No es frecuencia |
| `valor_fob_total` | Continua | US$ | No es frecuencia |
| `valor_cif_total` | Continua | US$ | No es frecuencia |
| `valor_item` | Continua | US$ | No es frecuencia. Base FOB o CIF según flujo (P-26) |
| `valor_flete` | Continua | US$ | No es frecuencia. Cobertura 55,6 % (P-28) |
| `valor_seguro` | Continua | US$ | No es frecuencia. Cobertura 15,1 % |

### 12.4 Variables temporales

| Campo | Escala | Observación |
|---|---|---|
| `fecha_aceptacion` | Intervalo (fecha) | **No marca el embarque** (P-23) |
| `fecha_doc_transp` | Intervalo (fecha) | Mejor aproximación al movimiento físico |
| `anio` | Intervalo / ordinal | Derivado |
| `mes` | Ordinal cíclica | Derivado; relevante para estacionalidad (P8) |
| `periodo` | Ordinal | Derivado `AAAA-MM`; eje natural de la serie |

### 12.5 Implicancias para el análisis

- Las **magnitudes continuas** (`valor_*`, `peso_*`) admiten suma, media y
  medidas de dispersión, pero solo dentro de una misma base de valoración y al
  grano correcto: `valor_item` a nivel de ítem, `valor_fob_total` deduplicado por
  declaración (P-18).
- Las **nominales** admiten moda, tablas de contingencia y participaciones, no
  promedios. Vale para `via_transporte`, `tipo_carga` y las partidas HS.
- `arancel` es nominal aunque parezca numérico: promediar códigos arancelarios
  no tiene sentido. Su utilidad está en agrupar por `hs2`, `hs4` o `hs6`.
- Los **ratios derivados** (US$/kg, flete sobre FOB, US$ por tonelada) son
  cuantitativos continuos construidos, y heredan las restricciones de cobertura
  de sus componentes.
- Las **frecuencias acumuladas** que interesan al estudio —participación de
  Pareto por partida, evolución acumulada del año— se construyen en la capa
  analítica; no existen en el origen.

## 13. Fuentes

- Dataset exportaciones 2026: https://datos.gob.cl/dataset/registro-de-exportacion-2026
- Dataset importaciones 2026: https://datos.gob.cl/dataset/registro-de-importacion-2026
- Diccionario de datos: https://datos.gob.cl/dataset/diccionario-de-datos-para-datos-abiertos-aduana
- Compendio de Normas, Anexo 51 (tablas de códigos): https://www.aduana.cl/compendio-de-normas-anexo-51/aduana/2009-11-19/163937.html
- Anexo 35 (Documento Único de Salida): https://www.aduana.cl/compendio-de-normas-anexo-35/aduana/2007-02-21/134024.html
- Esquema `VocabularioAduanas-v1-0.xsd`: https://www.aduana.cl/xml/esquemas/VocabularioAduanas-v1-0.xsd
