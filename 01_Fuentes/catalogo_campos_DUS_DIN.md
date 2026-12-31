# Catálogo de campos — DUS (exportaciones) y DIN (importaciones)

Servicio Nacional de Aduanas. Catálogo de los 84 campos del DUS y los 178 del DIN,
clasificados por relevancia para el estudio de comercio y logística Chile-Brasil, como
insumo para decidir qué explorar primero y qué descartar.

**Fuente de los nombres y glosas**: Diccionario de Datos para Datos Abiertos Aduana v2.0
(`02_Datos/external/aduanas/aduanas_campos_DUS_DIN_v2.0.xlsx`). El recuento de campos por
archivo (84 y 178) está verificado contra datos reales: ver `01_Fuentes/CL-01_aduanas_registros_dus_din.md`
para el DUS, y un archivo de importaciones (`importaciones-noviembre-2024.txt`) para el DIN.

**Escala de relevancia** (criterio propio, para el estudio de comercio y logística, no un
juicio sobre el valor administrativo o tributario del campo):

- **Alta** — responde directamente una pregunta de comercio, ruta o volumen.
- **Media** — aporta contexto, pero requiere una tabla de códigos aún no obtenida o su
  cobertura en los datos es parcial.
- **Baja** — uso analítico marginal o de calidad dudosa; explorar solo si algo más
  prioritario lo requiere.
- **Descartar** — trámite administrativo, tributario o fiscal interno del proceso aduanero,
  sin relación con el comercio o la logística del flujo.

Una glosa vacía significa que el propio diccionario de Aduanas no la documentó — no es un
error de esta extracción.

---

## 1. DUS — Documento Único de Salida (exportaciones)

**84 campos (se esperaban 84) — Alta: 28 · Media: 17 · Baja: 16 · Descartar: 23**

### 1.1 Cabecera (campos 1 a 61 — un valor por declaración)

| Pos | Campo | Glosa oficial | Tipo | Relevancia | Motivo |
|---|---|---|---|---|---|
| 1 | `FECHAACEPT` | para que se pueda hacer el match con la DUS | — | **Alta** | Fecha de la declaración; eje temporal del análisis (ver salvedad: no es la fecha de embarque). |
| 2 | `NUMEROIDENT` | *(sin glosa en el diccionario oficial)* | NUMBER(7) | **Alta** | Identificador único del DUS; clave para unir con bultos y documento de transporte. |
| 3 | `ADUANA` | Aduana | NUMBER(22) | **Media** | Aduana de tramitación; tabla de códigos parcial (Anexo 51-1). |
| 4 | `TIPOOPERACION` | Tipo Operación | NUMBER(22) | **Media** | Distingue exportación definitiva de otros regímenes; falta la tabla de códigos completa. |
| 5 | `CODIGORUTEXPORTADORPPAL` | Tipo de Rut | NUMBER(1) | **Baja** | Tipo de RUT, sin valor analítico por sí solo. |
| 6 | `NRO_EXPORTADOR` | Número único de exportador ( RUTEXPORTADORPPAL ) | NUMBER(8) | **Alta** | Correlativo anonimizado del exportador; permite medir concentración sin exponer identidad. |
| 7 | `PORCENTAJEEXPPPAL` | % Exportador Ppal | NUMBER(4) | **Baja** | Reparto entre exportador principal y secundario; uso marginal. |
| 8 | `COMUNAEXPORTADORPPAL` | Comuna Exportador | NUMBER(22) | **Media** | Origen geográfico fino del exportador; falta tabla de comunas. |
| 9 | `CODIGORUTEXPSEC` | Tipo de Rut | NUMBER(1) | **Descartar** | Exportador secundario: caso infrecuente, sin relevancia para el flujo agregado. |
| 10 | `NRO_EXPORTADOR_SEC` | Número único de exportador segundario ( RUTEXPSECUNDARIO ) | NUMBER(8) | **Descartar** | Ídem. |
| 11 | `PORCENTAJEEXPSECUNDARIO` | % Exportador secundario | NUMBER(4) | **Descartar** | Ídem. |
| 12 | `COMUNAEXPSECUNDARIO` | Comuna exportador secundario | NUMBER(22) | **Descartar** | Ídem. |
| 13 | `PUERTOEMB` | Cod. Puerto Embarque | NUMBER(22) | **Alta** | Puerto o paso de salida; base de la ruta logística. |
| 14 | `GLOSAPUERTOEMB` | Glosa Pto. Embarque | VARCHAR2(20) | **Alta** | Glosa del puerto de embarque; no requiere tabla externa. |
| 15 | `REGIONORIGEN` | Región de origen | NUMBER(2) | **Alta** | Región chilena de origen de la carga. |
| 16 | `TIPOCARGA` | Tipo de carga | CHAR(1) | **Alta** | Frigorizada/general/granel; tabla oficial confirmada (Anexo 51-12). |
| 17 | `VIATRANSPORTE` | Via de transporte | NUMBER(22) | **Alta** | Marítimo/aéreo/terrestre; tabla oficial confirmada (Anexo 51-13). Campo central del estudio. |
| 18 | `PUERTODESEMB` | Cod. Puerto Desembarque | NUMBER(22) | **Alta** | Puerto o paso de entrada en destino; define la ruta hacia Brasil. |
| 19 | `GLOSAPUERTODESEMB` | Glosa Pto. Desembarque | VARCHAR2(20) | **Alta** | Glosa del puerto de desembarque. |
| 20 | `PAISDESTINO` | Cod. Pais de destino | NUMBER(22) | **Alta** | País de destino; filtro base para aislar el flujo a Brasil (código 220). |
| 21 | `GLOSAPAISDESTINO` | Glosa Pais Destino | VARCHAR2(20) | **Alta** | Glosa del país de destino. |
| 22 | `NOMBRECIATRANSP` | Cia. de transporte | VARCHAR2(50) | **Alta** | Naviera/transportista; solo confiable en vía marítima (ver ficha CL-01, §5.1). |
| 23 | `PAISCIATRANSP` | Pais Cia. de transporte | NUMBER(22) | **Baja** | País de la compañía transportista; redundante con el nombre en la práctica. |
| 24 | `RUTCIATRANSP` | *(sin glosa en el diccionario oficial)* | NUMBER(9) | **Descartar** | Identificador fiscal de la transportista, sin uso analítico. |
| 25 | `DVRUTCIATRANSP` | *(sin glosa en el diccionario oficial)* | CHAR(1) | **Descartar** | Dígito verificador del RUT anterior. |
| 26 | `NOMBREEMISORDOCTRANSP` | *(sin glosa en el diccionario oficial)* | VARCHAR2(50) | **Baja** | Emisor del documento de transporte; solapa con el propio documento de transporte. |
| 27 | `RUTEMISOR` | *(sin glosa en el diccionario oficial)* | NUMBER(9) | **Descartar** | Identificador fiscal del emisor del documento. |
| 28 | `DVRUTEMISOR` | *(sin glosa en el diccionario oficial)* | CHAR(1) | **Descartar** | Dígito verificador del RUT anterior. |
| 29 | `CODIGOTIPOAUTORIZA` | *(sin glosa en el diccionario oficial)* | NUMBER(2) | **Descartar** | Trámite de autorización interno, sin relación con el flujo comercial. |
| 30 | `NUMEROINFORMEEXPO` | *(sin glosa en el diccionario oficial)* | NUMBER(6) | **Descartar** | Identificador de trámite del informe de exportación. |
| 31 | `DVNUMEROINFORMEEXP` | *(sin glosa en el diccionario oficial)* | VARCHAR2(1) | **Descartar** | Dígito verificador del campo anterior. |
| 32 | `FECHAINFORMEEXP` | *(sin glosa en el diccionario oficial)* | DATE(8) | **Baja** | Fecha administrativa del informe; no es la fecha de embarque ni de aceptación. |
| 33 | `MONEDA` | *(sin glosa en el diccionario oficial)* | NUMBER(22) | **Media** | Moneda de la transacción; en la práctica casi toda operación se declara en US$. |
| 34 | `MODALIDADVENTA` | *(sin glosa en el diccionario oficial)* | NUMBER(22) | **Media** | Condición de venta; tabla de códigos pendiente. |
| 35 | `CLAUSULAVENTA` | *(sin glosa en el diccionario oficial)* | NUMBER(22) | **Media** | Incoterm de la operación; tabla de códigos pendiente, alto valor si se obtiene. |
| 36 | `FORMAPAGO` | *(sin glosa en el diccionario oficial)* | NUMBER(22) | **Baja** | Forma de pago pactada; de interés financiero más que logístico. |
| 37 | `VALORCLAUSULAVENTA` | *(sin glosa en el diccionario oficial)* | NUMBER(22) | **Baja** | Monto según la cláusula de venta; redundante con FOB/CIF ya cubiertos. |
| 38 | `COMISIONESEXTERIOR` | *(sin glosa en el diccionario oficial)* | NUMBER(22) | **Descartar** | Gasto comercial accesorio, fuera del alcance logístico. |
| 39 | `OTROSGASTOS` | *(sin glosa en el diccionario oficial)* | NUMBER(22) | **Descartar** | Gasto residual sin desagregar; no permite atribución a un concepto. |
| 40 | `VALORLIQUIDORETORNO` | *(sin glosa en el diccionario oficial)* | NUMBER(22) | **Descartar** | Cálculo cambiario/tributario del retorno de divisas. |
| 41 | `NUMEROREGSUSP` | *(sin glosa en el diccionario oficial)* | NUMBER(10) | **Descartar** | Régimen suspensivo; caso especial, bajo volumen. |
| 42 | `ADUANAREGSUSP` | *(sin glosa en el diccionario oficial)* | NUMBER(22) | **Descartar** | Ídem. |
| 43 | `PLAZOVIGENCIAREGSUSP` | *(sin glosa en el diccionario oficial)* | NUMBER(3) | **Descartar** | Ídem. |
| 44 | `TOTALITEM` | N° total de itemes | NUMBER(22) | **Alta** | Cantidad de ítems de la declaración; controla la desagregación cabecera/ítem. |
| 45 | `TOTALBULTOS` | N° total de bultos | NUMBER(22) | **Alta** | Total de bultos declarados; insumo logístico directo. |
| 46 | `PESOBRUTOTOTAL` | Peso bruto total en Kg | NUMBER(22) | **Alta** | Peso bruto de la declaración; base de los indicadores de volumen. |
| 47 | `TOTALVALORFOB` | Total FOB en US$ | NUMBER(22) | **Alta** | Valor FOB de la declaración; usar deduplicado por DUS, nunca sumado sobre el archivo plano. |
| 48 | `VALORFLETE` | *(sin glosa en el diccionario oficial)* | NUMBER(22) | **Alta** | Flete declarado; único proxy de costo logístico disponible en la fuente (ficha CL-01, §10.7). |
| 49 | `CODIGOFLETE` | *(sin glosa en el diccionario oficial)* | CHAR(1) | **Baja** | Indicador de si el flete está o no incluido; complementario a VALORFLETE. |
| 50 | `VALORSEGURO` | *(sin glosa en el diccionario oficial)* | NUMBER(22) | **Media** | Seguro declarado; cobertura baja (15% de los DUS a Brasil). |
| 51 | `CODIGOSEG` | *(sin glosa en el diccionario oficial)* | CHAR(1) | **Baja** | Indicador de inclusión del seguro; complementario a VALORSEGURO. |
| 52 | `VALORCIF` | Total CIF en US$ | NUMBER(22) | **Media** | Valor CIF; cobertura baja porque el DUS se declara mayormente en FOB. |
| 53 | `NUMEROPARCIALIDAD` | *(sin glosa en el diccionario oficial)* | NUMBER(2) | **Baja** | Orden de la parcialidad dentro de un embarque fraccionado. |
| 54 | `TOTALPARCIALES` | *(sin glosa en el diccionario oficial)* | NUMBER(2) | **Baja** | Cantidad total de parcialidades del embarque. |
| 55 | `PARCIAL` | *(sin glosa en el diccionario oficial)* | VARCHAR2(2) | **Baja** | Indicador sí/no de embarque parcial. |
| 56 | `OBSERVACION` | *(sin glosa en el diccionario oficial)* | VARCHAR2(200) | **Descartar** | Campo de texto libre a nivel de cabecera, sin estructura, mayormente vacío. |
| 57 | `NUMERODOCTOCANCELA` | *(sin glosa en el diccionario oficial)* | NUMBER(10) | **Descartar** | Referencia a un documento que esta declaración cancela; caso administrativo puntual. |
| 58 | `FECHADOCTOCANCELA` | *(sin glosa en el diccionario oficial)* | DATE(8) | **Descartar** | Ídem. |
| 59 | `TIPODOCTOCANCELA` | *(sin glosa en el diccionario oficial)* | VARCHAR2(5) | **Descartar** | Ídem. |
| 60 | `PESOBRUTOCANCELA` | *(sin glosa en el diccionario oficial)* | NUMBER(12) | **Descartar** | Ídem. |
| 61 | `TOTALBULTOSCANCELA` | *(sin glosa en el diccionario oficial)* | NUMBER(6) | **Descartar** | Ídem. |

### 1.2 Ítem (campos 62 a 84 — un valor por línea de mercancía)

| Pos | Campo | Glosa oficial | Tipo | Relevancia | Motivo |
|---|---|---|---|---|---|
| 62 | `NUMEROITEM` | N° del item | NUMBER(22) | **Alta** | Correlativo del ítem dentro del DUS; clave a nivel de mercancía. |
| 63 | `NOMBRE` | Descrip. mercancia 1 | VARCHAR2(70) | **Alta** | Descripción de la mercancía (empaquetada con '~'); base de la clasificación por producto. |
| 64 | `ATRIBUTO1` | Descrip. mercancia 2 | VARCHAR2(30) | **Alta** | Atributo descriptivo de la mercancía; completa la descripción de NOMBRE. |
| 65 | `ATRIBUTO2` | Descrip. mercancia 3 | VARCHAR2(30) | **Alta** | Ídem. |
| 66 | `ATRIBUTO3` | Descrip. mercancia 4 | VARCHAR2(30) | **Media** | Ídem; a partir de aquí el campo empieza a venir vacío con más frecuencia. |
| 67 | `ATRIBUTO4` | Descrip. mercancia 5 | VARCHAR2(30) | **Media** | Ídem. |
| 68 | `ATRIBUTO5` | Descrip. mercancia 6 | VARCHAR2(30) | **Baja** | Ídem; cobertura baja en la práctica. |
| 69 | `ATRIBUTO6` | Descrip. mercancia 7 | VARCHAR2(30) | **Baja** | Ídem. |
| 70 | `CODIGOARANCEL` | SA | VARCHAR2(8) | **Alta** | Arancel a 8 dígitos; su HS6 es el pivote de homologación con la NCM brasileña. |
| 71 | `UNIDADMEDIDA` | Unidad Medida | NUMBER(22) | **Media** | Unidad de la cantidad declarada; solo se conoce el código 06=KN, falta el resto de la tabla. |
| 72 | `CANTIDADMERCANCIA` | Cantidad | NUMBER(22) | **Alta** | Cantidad física del ítem; junto con el peso, mide volumen. |
| 73 | `FOBUNITARIO` | FOB unitario en US$ | NUMBER(22) | **Media** | Precio unitario FOB; útil para detectar atipicidades de precio. |
| 74 | `FOBUS` | FOB item en US$ | NUMBER(22) | **Alta** | Valor FOB del ítem; base correcta para sumar valor (grano ítem, no cabecera). |
| 75 | `CODIGOOBSERVACION1` | Cod. Obs. 1 | NUMBER(3) | **Alta** | Observación 1; el código 68 identifica el acuerdo comercial invocado. |
| 76 | `VALOROBSERVACION1` | Valor Obs. 1 | VARCHAR2(10) | **Media** | Valor asociado a la observación 1. |
| 77 | `GLOSAOBSERVACION1` | Glosa Obs. 1 | VARCHAR2(30) | **Alta** | Glosa de la observación 1; de ahí se extrae el acuerdo comercial (ACEM, SIN ACUERDO...). |
| 78 | `CODIGOOBSERVACION2` | Cod. Obs. 2 | NUMBER(3) | **Media** | Observación 2 en la misma tripleta código/valor/glosa. |
| 79 | `VALOROBSERVACION2` | Valor Obs. 2 | VARCHAR2(10) | **Baja** | Valor asociado a la observación 2. |
| 80 | `GLOSAOBSERVACION2` | Glosa Obs. 2 | VARCHAR2(30) | **Media** | Glosa de la observación 2. |
| 81 | `CODIGOOBSERVACION3` | Cod. Obs. 3 | NUMBER(3) | **Media** | Observación 3 en la misma tripleta código/valor/glosa. |
| 82 | `VALOROBSERVACION3` | Valor Obs. 3 | VARCHAR2(10) | **Baja** | Valor asociado a la observación 3. |
| 83 | `GLOSAOBSERVACION3` | Glosa Obs. 3 | VARCHAR2(30) | **Media** | Glosa de la observación 3. |
| 84 | `PESOBRUTOITEM` | Peso bruto item en Kg | NUMBER(12) | **Alta** | Peso bruto del ítem; permite indicadores de volumen a nivel de producto. |

---

## 2. DIN — Declaración de Ingreso (importaciones)

**178 campos (se esperaban 178) — Alta: 21 · Media: 23 · Baja: 44 · Descartar: 90**

Sin validar todavía contra el pipeline del proyecto (`estructurar_dus.py` solo procesa DUS);
la relevancia se evaluó por analogía con los campos homólogos ya probados en el DUS.

### 2.1 Cabecera (campos 1 a 134 — un valor por declaración)

| Pos | Campo | Glosa oficial | Tipo | Relevancia | Motivo |
|---|---|---|---|---|---|
| 1 | `NUMENCRIPTADO` | Nº Encriptado Identificador de la operación | NUMBER(10) | **Alta** | Identificador único de la declaración de ingreso; clave del registro. |
| 2 | `TIPO_DOCTO` | Tipo de Operación | NUMBER(3) | **Baja** | Campo administrativo del formulario sin evidencia de uso analítico. |
| 3 | `ADU` | Código de Aduana | NUMBER(2) | **Media** | Aduana de tramitación; tabla de códigos parcial (Anexo 51-1). |
| 4 | `FORM` | Campo Form | NUMBER(2) | **Descartar** | Campo de formulario interno, sin significado documentado. |
| 5 | `FECVENCI` | Fecha de Vencimiento | DATE(8) | **Descartar** | Fecha de vencimiento de un plazo administrativo. |
| 6 | `CODCOMUN` | Código de Comuna Dirección del Importador | NUMBER(5) | **Media** | Comuna de dirección del importador; falta tabla de comunas. |
| 7 | `NUM_UNICO_IMPORTADOR` | Número único de Importador | NUMBER(8) | **Alta** | Correlativo anonimizado del importador; equivalente a NRO_EXPORTADOR del DUS. |
| 8 | `CODPAISCON` | Código País Consignante | NUMBER(3) | **Media** | País del consignante; puede diferir del país de origen de la mercancía. |
| 9 | `DESDIRALM` | Dirección Almacenamient | VARCHAR2(50) | **Descartar** | Dirección de almacenamiento en texto libre. |
| 10 | `CODCOMRS` | Código Comuna Almacén | NUMBER(5) | **Descartar** | Comuna del almacén; caso específico de régimen suspensivo. |
| 11 | `ADUCTROL` | Código Aduana de control | NUMBER(2) | **Descartar** | Aduana de control secundaria. |
| 12 | `NUMPLAZO` | Plazo | NUMBER(8) | **Descartar** | Plazo administrativo del trámite. |
| 13 | `INDPARCIAL` | Indicador de parcialidad | NUMBER(1) | **Baja** | Indicador de parcialidad de la declaración. |
| 14 | `NUMHOJINS` | Nº Hojas Insumos | NUMBER(3) | **Descartar** | Número de hojas de insumos; metadato de formulario. |
| 15 | `TOTINSUM` | Total Insumos | NUMBER(12) | **Descartar** | Total de insumos; propio de regímenes especiales, bajo volumen. |
| 16 | `CODALMA` | Cód. Almacén Particular | NUMBER(3) | **Descartar** | Código de almacén particular. |
| 17 | `NUM_RS` | Nº de Régimen Susp. | VARCHAR2(10) | **Descartar** | Número de régimen suspensivo. |
| 18 | `FEC_RS` | Fecha Régimen Susp. | DATE(8) | **Descartar** | Fecha del régimen suspensivo. |
| 19 | `ADUA_RS` | Aduana Régimen Susp. | NUMBER(2) | **Descartar** | Aduana del régimen suspensivo. |
| 20 | `NUMHOJANE` | Nº Hojas Anexas | NUMBER(3) | **Descartar** | Número de hojas anexas; metadato de formulario. |
| 21 | `NUM_SEC` | Cantidad de Secuencias | NUMBER(5) | **Baja** | Cantidad de secuencias/ítems de la declaración. |
| 22 | `PA_ORIG` | País de Origen | NUMBER(3) | **Alta** | País de origen de la mercancía; distinto del país de adquisición, clave para trazar a Brasil como origen real. |
| 23 | `PA_ADQ` | País de Adquisición | NUMBER(3) | **Media** | País de adquisición; útil para distinguir de PA_ORIG en triangulaciones. |
| 24 | `VIA_TRAN` | Vía de Transporte | NUMBER(2) | **Alta** | Vía de transporte; equivalente a VIATRANSPORTE del DUS, campo central. |
| 25 | `TRANSB` | Código de Transbordo | VARCHAR2(1) | **Media** | Indicador de transbordo; relevante para reconstruir la ruta efectiva. |
| 26 | `PTO_EMB` | Puerto de Embarque | NUMBER(3) | **Alta** | Puerto de embarque en origen. |
| 27 | `PTO_DESEM` | Puerto de Desembarque | NUMBER(3) | **Alta** | Puerto de desembarque en Chile; define el punto de entrada. |
| 28 | `TPO_CARGA` | Tipo de Carga | VARCHAR2(1) | **Alta** | Tipo de carga; homólogo del TIPOCARGA del DUS (Anexo 51-12). |
| 29 | `ALMACEN` | Código de Almacenista | VARCHAR2(3) | **Descartar** | Código de almacenista particular. |
| 30 | `FEC_ALMAC` | Fecha Recep. Almacenaje | DATE(8) | **Descartar** | Fecha de recepción en almacenaje; trámite interno del recinto. |
| 31 | `FECRETIRO` | Fecha de Retiro Mercanc. | DATE(8) | **Baja** | Fecha de retiro de la mercancía; podría aproximar el fin del trámite, pero es infrecuente. |
| 32 | `NU_REGR` | Nº Reg. Reconocimiento | NUMBER(6) | **Descartar** | Número de registro de reconocimiento (aforo físico). |
| 33 | `ANO_REG` | Año Reg. Reconocimiento | NUMBER(4) | **Descartar** | Año del registro de reconocimiento. |
| 34 | `CODVISBUEN` | Regla 1 o Visto bueno | NUMBER(1) | **Descartar** | Visto bueno de otro organismo (SAG, ISP, etc.); trámite regulatorio, no logístico. |
| 35 | `NUMREGLA` | Nmro. de Resolución | NUMBER(13) | **Descartar** | Número de resolución de la Regla 1. |
| 36 | `NUMANORES` | Año de Resolución | NUMBER(4) | **Descartar** | Año de la resolución. |
| 37 | `CODULTVB` | Cód. Últ. Declar. Regla 1 | NUMBER(3) | **Descartar** | Código de la última declaración con visto bueno. |
| 38 | `PAGO_GRAV` | Forma Pago Gravámenes | NUMBER(2) | **Baja** | Forma de pago de gravámenes; de interés tributario más que logístico. |
| 39 | `FECTRA` | Fecha de Trámite | DATE(8) | **Baja** | Fecha de trámite; anterior a la de aceptación, de valor limitado. |
| 40 | `FECACEP` | Fecha de Aceptación | DATE(8) | **Alta** | Fecha de aceptación; eje temporal del registro, homóloga de FECHAACEPT del DUS. |
| 41 | `GNOM_CIA_T` | Nombre Cía. Transport. | VARCHAR2(20) | **Alta** | Nombre de la compañía transportista; homólogo de NOMBRECIATRANSP. |
| 42 | `CODPAISCIA` | Código País Cía. Transp. | NUMBER(3) | **Baja** | País de la compañía transportista. |
| 43 | `NUMRUTCIA` | Rut Cía. Transportadora | NUMBER(8) | **Descartar** | RUT de la transportista. |
| 44 | `DIGVERCIA` | Dígito Verificador Cía. | VARCHAR2(1) | **Descartar** | Dígito verificador del RUT anterior. |
| 45 | `NUM_MANIF` | Nº de Manifiesto | VARCHAR2(15) | **Media** | Número de manifiesto de carga; potencial cruce con datos portuarios. |
| 46 | `NUM_MANIF1` | Nº de Manifiesto 1 | VARCHAR2(15) | **Baja** | Manifiesto complementario 1. |
| 47 | `NUM_MANIF2` | Nº de Manifiesto 2 | VARCHAR2(15) | **Baja** | Manifiesto complementario 2. |
| 48 | `FEC_MANIF` | Fecha de Manifiesto | DATE(8) | **Media** | Fecha del manifiesto; aproxima la llegada del medio de transporte. |
| 49 | `NUM_CONOC` | Nº Documento Transporte | VARCHAR2(30) | **Alta** | Número del documento de transporte (BL/guía); homólogo de NUMERODOCTRANSP del DUS. |
| 50 | `FEC_CONOC` | Fecha Documento Transp. | DATE(8) | **Alta** | Fecha del documento de transporte; referencia temporal más fiable que la de aceptación. |
| 51 | `NOMEMISOR` | Nombre Emisor | VARCHAR2(30) | **Baja** | Nombre del emisor del documento de transporte. |
| 52 | `NUMRUTEMI` | Rut Emisor Dcto.Transp. | NUMBER(8) | **Descartar** | RUT del emisor del documento. |
| 53 | `DIGVEREMI` | Dígito Verificador Emisor | VARCHAR2(1) | **Descartar** | Dígito verificador del RUT anterior. |
| 54 | `GREG_IMP` | Descripción Régimen Imp. | VARCHAR2(15) | **Media** | Descripción del régimen de importación; contexto del tipo de operación. |
| 55 | `REG_IMP` | Régimen de Importación | NUMBER(2) | **Media** | Código del régimen de importación; tabla de códigos pendiente. |
| 56 | `BCO_COM` | Código Banco Comercial | NUMBER(2) | **Descartar** | Banco comercial interviniente; de interés financiero, no logístico. |
| 57 | `CODORDIV` | Código Origen Divisas | NUMBER(1) | **Descartar** | Origen de las divisas usadas en el pago. |
| 58 | `FORM_PAGO` | Forma Pago Cobertura | NUMBER(2) | **Baja** | Forma de pago de la cobertura; homólogo de FORMAPAGO del DUS. |
| 59 | `NUMDIAS` | Número de Días | NUMBER(4) | **Descartar** | Plazo en días de la cobertura de pago. |
| 60 | `VALEXFAB` | Valor Ex-Fabrica | NUMBER(12) | **Baja** | Valor ex-fábrica; poco usado, la referencia estándar es el FOB. |
| 61 | `MONEDA` | Código de Moneda | NUMBER(3) | **Media** | Moneda de la transacción. |
| 62 | `MONGASFOB` | Gastos hasta FOB | NUMBER(12) | **Baja** | Gastos hasta el FOB; componente ya implícito en el valor FOB final. |
| 63 | `CL_COMPRA` | Código Cláusula Compra | NUMBER(1) | **Media** | Cláusula de compra (Incoterm); homóloga de CLAUSULAVENTA del DUS. |
| 64 | `TOT_ITEMS` | Nº total de Items | NUMBER(3) | **Alta** | Cantidad de ítems de la declaración. |
| 65 | `FOB` | Valor FOB | NUMBER(13) | **Alta** | Valor FOB de la declaración; usar deduplicado por declaración, no sumado sobre el archivo plano. |
| 66 | `TOT_HOJAS` | Nº total de Hojas | NUMBER(3) | **Descartar** | Número de hojas del formulario; metadato de trámite. |
| 67 | `COD_FLE` | Código del Flete | NUMBER(1) | **Baja** | Indicador de inclusión del flete. |
| 68 | `FLETE` | Valor del Flete | NUMBER(13) | **Alta** | Flete declarado; proxy de costo logístico, homólogo de VALORFLETE del DUS. |
| 69 | `TOT_BULTOS` | Total Bultos | NUMBER(6) | **Alta** | Total de bultos declarados. |
| 70 | `COD_SEG` | Código del Seguro | NUMBER(1) | **Baja** | Indicador de inclusión del seguro. |
| 71 | `SEGURO` | Monto del Seguro | NUMBER(13) | **Media** | Seguro declarado. |
| 72 | `TOT_PESO` | Total Peso | NUMBER(12) | **Alta** | Peso total de la declaración; base de los indicadores de volumen. |
| 73 | `CIF` | Valor CIF | NUMBER(13) | **Alta** | Valor CIF; en importaciones es la base habitual de valoración (a diferencia del DUS, que es FOB). |
| 74 | `NUM_AUT` | Nº Informe Importación | NUMBER(6) | **Descartar** | Número de informe de importación; trámite administrativo. |
| 75 | `FEC_AUT` | Fecha Informe de Import. | DATE(8) | **Descartar** | Fecha del informe de importación. |
| 76 | `GBCOCEN` | Observ. Banco Central | VARCHAR2(20) | **Descartar** | Observación del Banco Central; campo de uso interno del organismo. |
| 77 | `ID_BULTOS` | Identificación de Bultos | VARCHAR2(40) | **Baja** | Identificación de bultos en texto libre; mismo problema de calidad que en el DUS (ficha CL-01, §5.3). |
| 78 | `TPO_BUL1` | Tipo de Bulto 1 | NUMBER(3) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 79 | `CANT_BUL1` | Cantidad de Bultos 1 | NUMBER(6) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 80 | `TPO_BUL2` | Tipo de Bulto 2 | NUMBER(3) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 81 | `CANT_BUL2` | Cantidad de Bultos 2 | NUMBER(6) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 82 | `TPO_BUL3` | Tipo de Bulto 3 | NUMBER(3) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 83 | `CANT_BUL3` | Cantidad de Bultos 3 | NUMBER(6) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 84 | `TPO_BUL4` | Tipo de Bulto 4 | NUMBER(3) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 85 | `CANT_BUL4` | Cantidad de Bultos 4 | NUMBER(6) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 86 | `TPO_BUL5` | Tipo de Bulto 5 | NUMBER(3) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 87 | `CANT_BUL5` | Cantidad de Bultos 5 | NUMBER(6) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 88 | `TPO_BUL6` | Tipo de Bulto 6 | NUMBER(3) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 89 | `CANT_BUL6` | Cantidad de Bultos 6 | NUMBER(6) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 90 | `TPO_BUL7` | Tipo de Bulto 7 | NUMBER(3) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 91 | `CANT_BUL7` | Cantidad de Bultos 7 | NUMBER(6) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 92 | `TPO_BUL8` | Tipo de Bulto 8 | NUMBER(3) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 93 | `CANT_BUL8` | Cantidad de Bultos 8 | NUMBER(6) | **Baja** | Bloque repetido de tipo/cantidad de bulto (hasta 8 bultos por ítem); mismo problema de calidad que ID_BULTOS. |
| 94 | `CTA_OTRO` | Código Cuenta Advalorem | NUMBER(3) | **Descartar** | Cuenta contable de gravamen ad valorem; de interés tributario. |
| 95 | `MON_OTRO` | Monto Cuenta Advalorem | NUMBER(12) | **Descartar** | Monto de la cuenta anterior. |
| 96 | `CTA_OTR1` | Código Cuenta OTR1 | NUMBER(3) | **Descartar** | Cuenta contable de gravamen adicional; de interés tributario, no comercial. |
| 97 | `MON_OTR1` | Monto Cuenta OTR1 | NUMBER(12) | **Descartar** | Cuenta contable de gravamen adicional; de interés tributario, no comercial. |
| 98 | `CTA_OTR2` | Código Cuenta OTR2 | NUMBER(3) | **Descartar** | Cuenta contable de gravamen adicional; de interés tributario, no comercial. |
| 99 | `MON_OTR2` | Monto Cuenta OTR2 | NUMBER(12) | **Descartar** | Cuenta contable de gravamen adicional; de interés tributario, no comercial. |
| 100 | `CTA_OTR3` | Código Cuenta OTR3 | NUMBER(3) | **Descartar** | Cuenta contable de gravamen adicional; de interés tributario, no comercial. |
| 101 | `MON_OTR3` | Monto Cuenta OTR3 | NUMBER(12) | **Descartar** | Cuenta contable de gravamen adicional; de interés tributario, no comercial. |
| 102 | `CTA_OTR4` | Código Cuenta OTR4 | NUMBER(3) | **Descartar** | Cuenta contable de gravamen adicional; de interés tributario, no comercial. |
| 103 | `MON_OTR4` | Monto Cuenta OTR4 | NUMBER(12) | **Descartar** | Cuenta contable de gravamen adicional; de interés tributario, no comercial. |
| 104 | `CTA_OTR5` | Código Cuenta OTR5 | NUMBER(3) | **Descartar** | Cuenta contable de gravamen adicional; de interés tributario, no comercial. |
| 105 | `MON_OTR5` | Monto Cuenta OTR5 | NUMBER(12) | **Descartar** | Cuenta contable de gravamen adicional; de interés tributario, no comercial. |
| 106 | `CTA_OTR6` | Código Cuenta OTR6 | NUMBER(3) | **Descartar** | Cuenta contable de gravamen adicional; de interés tributario, no comercial. |
| 107 | `MON_OTR6` | Monto Cuenta OTR6 | NUMBER(12) | **Descartar** | Cuenta contable de gravamen adicional; de interés tributario, no comercial. |
| 108 | `CTA_OTR7` | Código Cuenta OTR7 | VARCHAR2(3) | **Descartar** | Cuenta contable de gravamen adicional; de interés tributario, no comercial. |
| 109 | `MON_OTR7` | Monto Cuenta OTR7 | NUMBER(12) | **Descartar** | Cuenta contable de gravamen adicional; de interés tributario, no comercial. |
| 110 | `MON_178` | Monto Cuenta 178 (IVA) | NUMBER(12) | **Descartar** | Monto de IVA; de interés tributario, no comercial ni logístico. |
| 111 | `MON_191` | Monto Total Giro  en US$  (191) | NUMBER(12) | **Descartar** | Monto total de giro en US$; de interés cambiario. |
| 112 | `FEC_501` | Fecha Vencimiento Cuota 501 | DATE(8) | **Descartar** | Cuota del plan de pago diferido de gravámenes; fuera del alcance del estudio. |
| 113 | `VAL_601` | Monto Cuota 601 | NUMBER(12) | **Descartar** | Cuota del plan de pago diferido de gravámenes; fuera del alcance del estudio. |
| 114 | `FEC_502` | Fecha Vencimiento Cuota 502 | DATE(8) | **Descartar** | Cuota del plan de pago diferido de gravámenes; fuera del alcance del estudio. |
| 115 | `VAL_602` | Monto Cuota 602 | NUMBER(12) | **Descartar** | Cuota del plan de pago diferido de gravámenes; fuera del alcance del estudio. |
| 116 | `FEC_503` | Fecha Vencimiento Cuota 503 | DATE(8) | **Descartar** | Cuota del plan de pago diferido de gravámenes; fuera del alcance del estudio. |
| 117 | `VAL_603` | Monto Cuota 603 | NUMBER(12) | **Descartar** | Cuota del plan de pago diferido de gravámenes; fuera del alcance del estudio. |
| 118 | `FEC_504` | Fecha Vencimiento Cuota 504 | DATE(8) | **Descartar** | Cuota del plan de pago diferido de gravámenes; fuera del alcance del estudio. |
| 119 | `VAL_604` | Monto Cuota 604 | NUMBER(12) | **Descartar** | Cuota del plan de pago diferido de gravámenes; fuera del alcance del estudio. |
| 120 | `FEC_505` | Fecha Vencimiento Cuota 505 | DATE(8) | **Descartar** | Cuota del plan de pago diferido de gravámenes; fuera del alcance del estudio. |
| 121 | `VAL_605` | Monto Cuota 605 | NUMBER(12) | **Descartar** | Cuota del plan de pago diferido de gravámenes; fuera del alcance del estudio. |
| 122 | `FEC_506` | Fecha Vencimiento Cuota 506 | DATE(8) | **Descartar** | Cuota del plan de pago diferido de gravámenes; fuera del alcance del estudio. |
| 123 | `VAL_606` | Monto Cuota 606 | NUMBER(12) | **Descartar** | Cuota del plan de pago diferido de gravámenes; fuera del alcance del estudio. |
| 124 | `FEC_507` | Fecha Vencimiento Cuota 507 | DATE(8) | **Descartar** | Cuota del plan de pago diferido de gravámenes; fuera del alcance del estudio. |
| 125 | `VAL_607` | Monto Cuota 607 | NUMBER(12) | **Descartar** | Cuota del plan de pago diferido de gravámenes; fuera del alcance del estudio. |
| 126 | `TASA` | Tasa de Interés Aplicada | NUMBER(5) | **Descartar** | Tasa de interés aplicada al pago diferido. |
| 127 | `NCUOTAS` | Nº Total de Cuotas | NUMBER(1) | **Descartar** | Número total de cuotas del pago diferido. |
| 128 | `ADU_DI` | Aduana D.I. Pago Diferido | NUMBER(2) | **Descartar** | Aduana del pago diferido. |
| 129 | `NUM_DI` | Nº de Identif. Pago Diferido | VARCHAR2(16) | **Descartar** | Identificador del pago diferido. |
| 130 | `FEC_DI` | Fecha D.I. Pago Diferido | DATE(8) | **Descartar** | Fecha del pago diferido. |
| 131 | `MON_699` | Monto total diferido (699) | NUMBER(12) | **Descartar** | Monto total diferido; trámite de financiamiento del pago de gravámenes. |
| 132 | `MON_199` | Monto Cuota Contado (199) | NUMBER(12) | **Descartar** | Monto de la cuota al contado; ídem. |
| 133 | `NUMITEM` | Número de Item | NUMBER(3) | **Alta** | Correlativo del ítem dentro de la declaración; clave a nivel de mercancía. |
| 134 | `DNOMBRE` | Nombre de la Mercancía | VARCHAR2(50) | **Alta** | Nombre de la mercancía; homólogo de NOMBRE del DUS. |

### 2.2 Ítem (campos 135 a 178 — un valor por línea de mercancía)

| Pos | Campo | Glosa oficial | Tipo | Relevancia | Motivo |
|---|---|---|---|---|---|
| 135 | `DMARCA` | Atributo 1 | VARCHAR2(30) | **Alta** | Atributo 1 de la mercancía (marca); completa la descripción. |
| 136 | `DVARIEDAD` | Atributo 2 | VARCHAR2(30) | **Media** | Atributo 2 de la mercancía (variedad). |
| 137 | `DOTRO1` | Atributo 3 | VARCHAR2(30) | **Media** | Atributo 3 de la mercancía. |
| 138 | `DOTRO2` | Atributo 4 | VARCHAR2(30) | **Baja** | Atributo 4 de la mercancía; cobertura baja en la práctica. |
| 139 | `ATR-5` | Atributo 5 | VARCHAR2(30) | **Baja** | Campo administrativo del formulario sin evidencia de uso analítico. |
| 140 | `ATR-6` | Atributo 6 | VARCHAR2(30) | **Baja** | Campo administrativo del formulario sin evidencia de uso analítico. |
| 141 | `SAJU-ITEM` | Signo del Ajuste | VARCHAR2(1) | **Baja** | Campo administrativo del formulario sin evidencia de uso analítico. |
| 142 | `AJU-ITEM` | Monto Ajuste del Item | NUMBER(12) | **Baja** | Campo administrativo del formulario sin evidencia de uso analítico. |
| 143 | `CANT-MERC` | Cantidad de Mercancías | NUMBER(13) | **Baja** | Campo administrativo del formulario sin evidencia de uso analítico. |
| 144 | `MERMAS` | Mermas | NUMBER(12) | **Baja** | Merma declarada; de interés operativo puntual, cobertura muy baja. |
| 145 | `MEDIDA` | Código Unidad de Medida | NUMBER(2) | **Media** | Unidad de medida de la cantidad; falta la tabla de códigos. |
| 146 | `PRE-UNIT` | Precio Unitario Fob | NUMBER(14) | **Baja** | Campo administrativo del formulario sin evidencia de uso analítico. |
| 147 | `ARANC-ALA` | Código Arancel Aladi | VARCHAR2(8) | **Baja** | Campo administrativo del formulario sin evidencia de uso analítico. |
| 148 | `NUMCOR` | Nº Correlativo Arancel | NUMBER(2) | **Descartar** | Correlativo del arancel dentro del ítem; metadato de formulario. |
| 149 | `NUMACU` | Nº Acuerdo Comercial | NUMBER(3) | **Alta** | Número de acuerdo comercial invocado; homólogo del acuerdo detectado vía observación en el DUS, pero aquí es un campo propio y directo. |
| 150 | `CODOBS1` | Código Observación 1 | VARCHAR2(2) | **Media** | Observación del ítem (bloque 1 a 4); glosa libre, sin catálogo de códigos confirmado. |
| 151 | `DESOBS1` | Descripción Observación 1 | VARCHAR2(30) | **Media** | Observación del ítem (bloque 1 a 4); glosa libre, sin catálogo de códigos confirmado. |
| 152 | `CODOBS2` | Código Observación 2 | VARCHAR2(2) | **Media** | Observación del ítem (bloque 1 a 4); glosa libre, sin catálogo de códigos confirmado. |
| 153 | `DESOBS2` | Descripción Observación 2 | VARCHAR2(30) | **Media** | Observación del ítem (bloque 1 a 4); glosa libre, sin catálogo de códigos confirmado. |
| 154 | `CODOBS3` | Código Observación 3 | VARCHAR2(2) | **Media** | Observación del ítem (bloque 1 a 4); glosa libre, sin catálogo de códigos confirmado. |
| 155 | `DESOBS3` | Descripción Observación 3 | VARCHAR2(30) | **Media** | Observación del ítem (bloque 1 a 4); glosa libre, sin catálogo de códigos confirmado. |
| 156 | `CODOBS4` | Código Observación 4 | VARCHAR2(2) | **Media** | Observación del ítem (bloque 1 a 4); glosa libre, sin catálogo de códigos confirmado. |
| 157 | `DESOBS4` | Descripción Observación 4 | VARCHAR2(30) | **Media** | Observación del ítem (bloque 1 a 4); glosa libre, sin catálogo de códigos confirmado. |
| 158 | `ARANC-NAC` | Código Arancel Armonizado | VARCHAR2(8) | **Baja** | Campo administrativo del formulario sin evidencia de uso analítico. |
| 159 | `CIF-ITEM` | Valor Cif del Item | NUMBER(12) | **Baja** | Campo administrativo del formulario sin evidencia de uso analítico. |
| 160 | `ADVAL-ALA` | Porcentaje Advalorem | NUMBER(6) | **Baja** | Campo administrativo del formulario sin evidencia de uso analítico. |
| 161 | `ADVAL` | Código Cuenta Advalorem | NUMBER(3) | **Descartar** | Cuenta contable del ad valorem. |
| 162 | `VALAD` | Monto Cuenta Advalorem | NUMBER(12) | **Descartar** | Monto de la cuenta anterior. |
| 163 | `OTRO1` | Porcentaje de Otro1 | NUMBER(10) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 164 | `CTA1` | Código de Cuenta Otro1 | NUMBER(3) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 165 | `SIGVAL1` | Signo Valor 1 (+/-) | VARCHAR2(1) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 166 | `VAL1` | Monto Impuesto Otro1 | NUMBER(12) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 167 | `OTRO2` | Porcentaje de Otro2 | NUMBER(10) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 168 | `CTA2` | Código de Cuenta Otro2 | NUMBER(3) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 169 | `SIGVAL2` | Signo Valor 2 (+/-) | VARCHAR2(1) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 170 | `VAL2` | Monto Impuesto Otro2 | NUMBER(12) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 171 | `OTRO3` | Porcentaje de Otro3 | NUMBER(10) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 172 | `CTA3` | Código de Cuenta Otro3 | NUMBER(3) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 173 | `SIGVAL3` | Signo Valor 1 (+/-) 3 | VARCHAR2(1) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 174 | `VAL3` | Monto Impuesto Otro3 | NUMBER(12) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 175 | `OTRO4` | Porcentaje de Otro4 | NUMBER(10) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 176 | `CTA4` | Código de Cuenta Otro4 | NUMBER(3) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 177 | `SIGVAL4` | Signo Valor 1 (+/-) 4 | VARCHAR2(1) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |
| 178 | `VAL4` | Monto Impuesto Otro4 | NUMBER(12) | **Descartar** | Impuesto adicional del ítem (bloque 1 a 4); de interés tributario, no comercial. |

---

## 3. Lectura para explorar/descartar

**Núcleo común a ambos flujos** (correlativo del importador/exportador anonimizado, vía de
transporte, tipo de carga, puerto de embarque/desembarque, país, arancel, peso, cantidad y
valor FOB/CIF a nivel de ítem) es el que ya sostiene el trabajo hecho sobre el DUS y debería
sostener el de importaciones sin necesidad de más campos.

**Bloques completos para descartar de entrada**, por ser trámite de pago diferido de
gravámenes o cuentas tributarias, no comercio ni logística:

- DIN: `FEC_50X`/`VAL_60X` (7 cuotas), `CTA_OTR1-7`/`MON_OTR1-7`, `OTRO1-4`/`CTA1-4`/`SIGVAL1-4`/`VAL1-4`,
  `NUM_DI`, `FEC_DI`, `MON_699`, `MON_199`, `TASA`, `NCUOTAS`, `ADU_DI`, `MON_178`, `MON_191`.
- DUS: `NUMERODOCTOCANCELA`/`FECHADOCTOCANCELA`/`TIPODOCTOCANCELA`/`PESOBRUTOCANCELA`/`TOTALBULTOSCANCELA`
  (cancelación de otro documento), `COMISIONESEXTERIOR`, `OTROSGASTOS`, `VALORLIQUIDORETORNO`.

**Diferencia relevante entre los dos flujos**: el DUS declara mayormente en FOB (`VALORCIF`
cubre solo 17% de los DUS a Brasil, según la ficha CL-01), mientras que el DIN trae `CIF`
como campo propio de cabecera — en importaciones el valor CIF podría estar mejor cubierto y
merece revisarse primero.

**Pendiente antes de dar la relevancia del DIN por definitiva**: falta perfilar cobertura
real (vacíos, distintos valores) igual que se hizo con el DUS antes de fijar su ficha de
fuente. Esta clasificación es de gabinete, a partir de la glosa y la analogía con el DUS.
