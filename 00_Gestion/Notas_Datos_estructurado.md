# Notas de trabajo con datos — Servicio Nacional de Aduanas

Versión estructurada de `Notas Datos.txt`, que se conserva sin modificar como
original. Aquí se ordenan las mismas observaciones por tema, se separan los
hechos de las decisiones y de los aprendizajes, y se enlaza cada punto con la
ficha de fuente `01_Fuentes/CL-01_aduanas_registros_dus_din.md`.

---

## 1. Naturaleza de la fuente

| Aspecto | Descripción |
|---|---|
| Publicación | Mensual, en lotes |
| Temporalidad | Series temporales de datos fríos (batch), no flujo en tiempo real |
| Formato | Texto plano serializado, tabular, **sin encabezados** |
| Archivos por mes | Tres por flujo: registro principal, bultos y documentos de transporte |
| Compresión | RAR (mayoritario) y ZIP, con volúmenes multiparte |

El servicio no entrega los datos armonizados: la estructura tabular existe pero
carece de la fila de encabezado, por lo que el significado de cada columna solo
se obtiene cruzando con el diccionario oficial de datos.

---

## 2. El proceso de trabajo, en el orden en que ocurrió

### 2.1 Extracción y carga

1. Identificación, descarga y organización de los archivos de datos.
2. Reconocer en el enunciado del problema qué trabajo de datos se requiere.
3. Explorar el conjunto para ver qué datos se necesitan.
4. Lectura de los sets de datos **y del manual de datos**.
5. Crear el ambiente virtual: `python3 -m venv .venv` y `source .venv/bin/activate`.
6. Instalar las librerías correspondientes.
7. Descomprimir los RAR, que entregan archivos `.txt`.
8. Convertir los `.txt` a CSV con encabezados estandarizados.

### 2.2 Qué se automatizó

- Descarga desde la instancia institucional, accediendo a la API del portal para
  enumerar los recursos y construir el script de descarga.
- Descompresión de los RAR en las mismas carpetas de destino.
- Transformación de `.txt` a CSV estandarizando encabezados según el tipo de
  archivo: exportación (DUS), importación (DIN), bultos y documentos de transporte.

---

## 3. Fricciones encontradas y cómo se resolvieron

### 3.1 El IDE no reconoce el entorno virtual

**Síntoma:** el archivo no se ejecuta en el IDE, que no encuentra las librerías
instaladas y arroja un error constante.

**Causa:** el intérprete seleccionado no es el del entorno virtual del proyecto.

**Solución:** instalar el entorno de Python en la carpeta del proyecto y ejecutar
siempre `source .venv/bin/activate` antes de correr los scripts. Verificar qué
intérprete está activo antes de diagnosticar cualquier otra cosa.

Hay que tener instalados las librerias: JSON; Request;

### 3.2 Separador y codificación

**Síntoma:** la estructura de la información se altera por completo al cargar.

**Causa:** confundir el separador (`;` frente a `,`) desplaza todas las columnas.
Y el *encoding* determina cómo se procesan los caracteres: si no corresponde al
idioma en que está escrito el archivo, los caracteres acentuados fallan o se
corrompen.

**Solución:** identificar ambos leyendo el archivo en crudo antes de programar la
carga. En esta fuente: separador `;` y codificación ISO-8859-1.

### 3.3 Rutas absolutas frente a rutas relativas

**Observación:** para que el script ubique la información sin depender de rutas
absolutas, lo ideal es tener la carpeta de datos en la raíz del proyecto.

### 3.4 Carpetas con nombres no normalizados

**Síntoma:** la automatización que deduce el año leyendo el nombre de la carpeta
falla cuando esos nombres no siguen una convención.

**Decisión:** no confiar en la carpeta de año. Buscar el dato en la carpeta
contenedora inmediata del archivo, o mejor, en el propio archivo. Fiarse de una
normalización que no existe genera problemas de consistencia.

Este problema se puede solucionar indexando metadatos al archivo de manera estandarizada. Se podria agregar metadatos sobre procedencia, fecha de generación, contenido, tamaño, responsable, etc..

---

## 4. El problema del layout inestable

Los archivos de importación **no mantienen la misma cantidad de campos a lo largo
del tiempo**: hay un formato para los primeros años y otro desde que se
añadieron campos de registro adicionales, lo que rompe la igualdad de columnas
entre periodos.

**Consecuencia:** un script escrito suponiendo una estructura única habría
fallado en los primeros años de la serie, o peor, habría desalineado columnas en
silencio.

**Decisión:** evaluar primero qué datos se necesitan realmente. En vez de
extraer los 158 y más campos —que cargarían gigabytes en memoria— precisar el
subconjunto a trabajar, verificar que esos campos sean localizables en todos los
periodos, y recién entonces cargarlos.

> **Principio de trabajo**: en todo planteamiento del problema hay que
> identificar el problema a resolver y sus requerimientos, definir los
> conceptos, definir los datos y evaluar si son pertinentes al planteamiento.

---

## 5. Criterios de diseño de los scripts

### 5.1 Primer script

- **Un script de extracción por tipo de procedimiento.** Exportación e
  importación tienen layouts notablemente distintos; unificarlos en un solo
  proceso arriesga la consistencia y la integridad de los datos.
- **Un script propio por periodo de layout.** Hay diferencias de estructura y
  nombres distintos para la misma información entre épocas, así que conviene un
  procedimiento para el layout antiguo y otro para el moderno.
- **Almacenamiento en un directorio general** con subdirectorios por flujo, y
  dentro de cada uno una carpeta por año con los archivos a nivel mensual. Lo
  mismo para importación, bultos y documentos de transporte.
- **No leer la carpeta del año** para deducir el periodo (ver 3.4).

### 5.2 Segundo script

- **Cada campo debe llevar su clasificación y la pregunta que responde**, para
  que al final del procesamiento el catálogo de datos quede explícito.
- **Separar por funcionalidades.** Lo común a varios scripts se extrae a un
  módulo que los demás consumen, como una capa de servicios compartidos; cada
  script corre después con sus propias particularidades.

### 5.3 Verificación esperada

Doce archivos por carpeta y por año en cada flujo.

---

## 6. Aprendizaje metodológico principal

> La evaluación del **tipo de dato** debió hacerse **antes**, y estar considerada
> en la definición de los datos a procesar. Ahí correspondía definir los tipos de
> variable a usar en los análisis estadísticos.

Este punto se recoge para trabajos futuros y motivó la sección de clasificación
estadística de variables incorporada a la ficha CL-01 ubicada en el directorio de fuentes.

### La secuencia correcta

1. **Ingeniería de requisitos** — evaluar la problemática, definir y describir
   los requerimientos.
2. **Definición de los datos** — qué datos se usarán, de qué tipo y con qué
   composición. El resultado se formaliza como **contrato de datos**.
3. **Evaluación de las fuentes** — formatos, series, nomenclaturas.
4. **Recién entonces**, la extracción, la carga y el análisis descriptivo.

En este proyecto la secuencia se recorrió parcialmente al revés: se extrajo
primero y se tipificó después. El costo fue reprocesar la selección de campos
más de una vez.

---

## 7. Decisión sobre datos sin identificación

La herramienta detectó vacíos de identificación en ciertos campos —códigos sin
tabla de referencia publicada—. Para fines de este análisis **se omiten**, con el
criterio de no introducir ruido en los estudios. Quedan registrados como
pendientes en la sección de tablas de códigos de la ficha CL-01, por si se
consiguen más adelante.

---


## 8. Resultados de la Extracción. 

Como resultado se obtuvo 1 directorio con 4 subdirectorios de los procedimientos (Bultos, Docs, Export, Import). Dentro de cada directorio se almacenan carpetas con el Año del los datos y un resumen con los archivos procesados. 

**Los resumenes de los archivos procesados en ciertos casos no son consistentes en Importaciones 2003-2007 y exportaciones para los años 2014-2015**. Aquellos archivos que presentan inconsistencias se debe realizar un evaluación espejo con los archivos fuentes para verificar su consistencia. Aplicar un script de extracción individual y hacer un cruce de información. 

Si bien al revisar las carpetas están, en el registro-log de extracción no. Posibles hipotesis: a.- Un pre-procesmiento previo debido a la reformulación del trabajo con los datos; b.- Una falla del script en la composición del log; c.- Una incosistencia del script al no poder extraer los datos, duplicando datos previos. 

Para finalizar el proceso de Extracción - Ingesta - Estructuración, hay que verificar lo anterior. Indispensable para poder avanzar con los procesos de limpieza.

# 9. Un paso para atras. Revisión de catálogo de aduanas, consulta de la api

Antes de avanzar con la consistencia de los script para ver porque esa incosistencia de la extracción y los resultados. Revisare y documentare todos los scripts. 

Empiezo por el de **consultad_aduana.py** que consulta los documentos disponibles por el servicio nacional de aduanas. Hay que ver que todos los archivos que se suponene que están disponibles efectivamente esten disponibles y el agente no haya realizado un espejo de otros archivos para cumplir con el objetvio. 

# Habia un problema. 

al revisar en profundidad los set de datos disponibles y al realizar diferentes consultas a la api de los datos. Evidencie que no estan ni de cerca la cantidad de datos que estabamos por cerrar. Esto genera un reeplanteamiento general de todo lo construido hasta ahora, no me puedo fiar de los script de carga y extración. Tengo que revisar estas fases para detectar donde esta la incosistencia.


Hay que evaluar si es necesario las modificaciones en los script que normalizan los nombres y encabezados de los archivos. y exponer en realidad los datos de los que son utiles. 



Todo Script que realize para trabajar llamadas a api debe tener dependiendo del contexto la siguiente estructura: 

0.- Configuración y variables constantes: Aqui se definen las importaciones, las rutas de archivos y directorios, vairables de entornor, nombres, formatos, apis, reintentos, timeout. Todo en mayúsculas. 

1.- Mensajeria al usuario: bloques de codigo que informen al usuario sobre el estado del proceso 'Clase Logger'. Entregando información a la consola y opcionalmente a un log si requiere posteriormente información persistente sobre el proceso(ejmp. Fecha de ejecución, archivos procesados, tamaños de archivos, volumen procesado, etc). 
El objetivo de esta mensajeria a consola es que el usuario visualize las fases en que se va procesando el script y no un bloques grandes de texto. 

2.- Consultas Cliente HTTP 'con reintentos': bloque que realiza la solicitud de GET a la URL proporcionada. Reintentando la solicitud si esta falla hasta el maximo definido en el bloque 0 de configuración. Valida el resultado, manejando y distinguiendo los distintos errores HTTP posibles.

3.- Manejar errores al traer solicitudes GET: manejo de excepciones si me devuelve un objeto no deseado. Si se procesan varios documentos tratar de realizar un bucle para ir trayendo todos, este mismo bucle se puede utilizar para construir parametros de extración de datos, serializar correctamente los datos, extraerlos o eliminarlos sin no se encuentra


**consulta_aduanas.py** realiza la consulta de los archivos disponibles con formato .rar, y parsea su información importante en formato json para poder revisarlos y precisar los archivos que deberian descargarse. Sobre ese json se podrian realizar extracciones de titulo, tamaño y fechas, para realizar aun más una reducción. 
 
  Defensivo ante errores y entregar información a los usuarios sobre el error. Consistente en la salida de los datos y separa las salidas según el producto que esta genere. Manetenerlo especifico, reducido, práctico y resiliente.  

Algo curiosos en el script de este flujo de descarga es que se debe realizar una sanitización de nombre de los directorios, Tambien elimina los carcteres de control 



Resultado: 

RECUENTO FINAL
  Datasets revisados:        51
    con archivos .rar:       49
    sin archivos .rar:       2
  Archivos (recursos) total: 2005
    .rar (cumplen):          1969
    no .rar (no cumplen):    36
        XLSX: 30
        ZIP: 4
        TXT: 1
        DOCX: 1
  Tamaño total de los .rar:  7.4 GB


**decargar_aduanas.py** Debe descargar en exactitud la misma cantidad de archivos que consulto el script de consulta. Para eso hay que introducir la distinción de solo archivos .rar o consumir el json que produjimos anterioremente y descargar los recursos por id e indexar los datos en el titulo sobre la fecha y la actividad.   

Para ser más agil en la programación se deben especificar el código a trabajar. Creo que es bien útil, promptear un posible patrón del codigo a alto nivel, corregir y mejorar ese patron con inteligencia artificial y luego pedir el codigo comentado. 

Ser proligo y no dejar que la inteligencia artificial modifique nomenclaturas, nombre de variables, nombre de funciones, estrucutras o flujos del trabajo. Puede programar perfectamente, pero uno debe ser los suficientemente capaza de manipular esa capacidad para desarrollar un trabajo pulcro. 


Este archivo script puede correr con -v que entrega mucha más información al ejecutante del codigo sobre los procesos y los trabajos que se realizan distinguiedo entre los avisos e informaicón. 


16/08
-- Logre encontrar el script antiguo y conciliar, la resolución de nombres de os input y output c con la programación defensiva, con manejo de errores y mensajeria a usuario. 


**extraer_catalogos_anexo51.py**




**extraer_comprimidos.py**





(Avanzar con los pendientes primeros antes de esto.)
(Ahora, que nos dice la literatura especializada cerca de esto. "Fundamentos sobre Ingenieria de Datos - Joe Reis")



**NOTAS**
Creo que sobre complejize el tema de obtener datos 100% fiables y puros si mi objetivo era obtener un set de datos con los que practicar ingenieria de datos. Esta bien, creo que al delegar parte del trabajo a un agente, no interiorice toda la fricción del aprendizaje y por lo tante dude de los alcances de mi trabajo, pensando en refactorizar los script que trabaje anteriormente y que en la medida que valide que los años descargado y descomprimidos son en general similares a los años que tengo procesados asumire como validos. 


Ahora, tengo que hacer compatibles dos elementos. La primera fase que refactorize correspondiente a la consulta sobre los archivos disponibles en la API, la descarga de los comprimidos, la extracción de los catalogos y la extraccion de comprimidos. 

Segunda, el script que estrucutra exportaciones + documentos + bultos, más todos los scripts que normalizan las operaciones bultos, importaciones, documentos de transportes. El orden sería: Primero, normalizar los archivos de las operaciones; Segundo, estructurar el dus con docs y bults ya sea mediante script o con un join posteriormetne. 

Además en fuentes tengo el compendio de normas anexo 51 para poder realizar conversiones de datos numericos a datos textuales. Esto para habilitar elementos como los paises, tipo de operaciones etc.. 

Tengo que sincronizar mediante algun elemento, se me ocurre tratar de dejar los archivos descomprimidos en un estado identico al que se trabajo anteriormente desde, raw en interim para procesarlo despues hacia procesed. Intentar conectar por ahi, para no tener que refactorizar el codigo que sigue a la parte 2. 

en todo caso, tengo intactos los documentos procesado, integros. Tengo que ver que script dejaba los dus_itm en interim.
Docs no tiene tanta relevancia para los analisis de comercio. 

Avanzar en otra etapa, pero me sirvio para revisar mis codigos, aprender un poco sobre estructura de codigo buenas practicas, mensajes a usuario, manejos de errores y de rigurosidad para el trabajo


**Dejare para más adelante la refactorización de los codigos. Me quedare con los dasets procesados, en Exportaciones, Importaciones, Docs y Bultos. Realizar los joins para exportaciones y bultos para la asociación por items. Aplicar la extracción de los catalogos_anexos y el script para transformar los datos numericos a la variables cualitativas ordinales o nominales. Almacenamiento - Procesamiento - analistica - visualización en GCP.**


1. parte **falta mejorar** extraer_





## 9. Herramientas de análisis

Trabajar con Python y pandas sobre *dataframes*, usando las librerías para las
operaciones de analítica descriptiva.


Flujo de Trabajo Scripts: 

consulta_aduanas.py -> descargar_aduanas_conciliado.py -> extraer_comprimidos.py -> 


**Tengo dudas sobre la eficiencia de la estructura de los archivos. No deberia ir cada conjunto de datos crudos con sus script, y realizar esa capa de extracción en un directorio con una relación comun. Preguntar sobre fiabilidad, convenciones. 


Cloud. 

Tengo que poder cargar los datos en un data lake, en formato parquet particionado por año y mes. Un s3 particionado por año y mes. Glue data catalogs para gestionar **metadatos**. Hay que ver los similes en GCP


Necesito realizar un script para normalizar los anexos, tiene la mayoria una estructura clave valor que tengo que cruzar con los datasets. Ahora, que solución de ingenieria es más eficicente, generar el cruce en consulta o almacenar la información asi?? 
Que es más eficiente, es mejor realizar esa normalización en sql o en un script de python. 


Se puede complejizar este ejercicio aplicando procesamiento en paralelo, pero es una función compleja. Puede ser para más adelante cuando ya tenga más experiencia y versatilidad en el manejo de datos. 

01/11

Un Arquivo delta con parquet permitiria realizar una trazabilidad de los cambios de los archivos, identificando cada capa de procesamiento, con que se ejecuto, como, cuando, etc.. 
Esto también serviria para revertir alguna transformación que no fuera de nuestro interes. 


***

## Transformación. 

** Concilacion con el anexo 51**

Los anexos que necesito son para el dus son :

1.- Aduanas Anexo 51 - 1 Correspone a la aduana tramitación. 

2.- Tipo de operación 51 - 2

3.- comuna operador Origen fino del exportador 51 - 39 

4.- Región de Origen Anexo 51 - 44

5.- via transporte

6.- Tipo carga. 

Formule con IA un script para poder transformar los codigos de los campos en las glosas que describe el anexo. Para mayor presición no mezclar transformación de datos numericos y con caracteres, generar bloques de código par cada transformación según el tipo de dato pertinente. 


---

## 10. Conciliación de fuentes y registros (2026-12-30)

Se cerró la revisión de la capa de extracción con la evaluación espejo
(`03_Scripts/Auditoria/300_evaluar_espejo.py`) y las siguientes decisiones:

- **Registro completo:** se agregaron las 44 filas que faltaban en
  `_registro_*.csv` para meses ya procesados de 2014–2015 (Export 15, Bultos
  14, Docs 15). Los `archivo_origen`, columnas, filas y estados se tomaron del
  crudo y del CSV procesado; todos los conteos coinciden con la evaluación
  espejo.
- **Duplicados eliminados (16 periodos):** se definió la fuente canónica y se
  borraron los `.txt` no canónicos, conservando los `.rar` originales:
  - Bultos 2006-01: se conservó `exportaciones-enero-2006-bultos/…Bultos.txt`;
    se eliminó la copia idéntica que estaba bajo la carpeta de Documentos de
    Transporte.
  - Bultos 2019-10: se conservó la carpeta sin sufijo de recurso; se eliminó
    la copia idéntica bajo `…-bultos__4c135c58`.
  - Docs 2023-05: no era un duplicado real. El archivo rotulado
    `Exportaciones junio mayo 2023…` contiene datos de **junio** (42.541 filas,
    fechas de declaración de junio); se reetiquetó como Docs 2023-06 y su
    carpeta se renombró a `exportaciones-junio-2023-documentos-de-transporte`.
    El canónico de mayo es `Exportaciones mayo 2023…` (47.151 filas). Se
    regeneraron los CSV de Docs 2023-05 y 2023-06 para corregir la salida de
    2023-05, que antes contenía el archivo de junio.
  - Import 2007 (12 meses): se conservó la versión por partes
    (`*-2007-importaciones`, catálogo `15fa27c6`, publicada en 2017), que es
    superconjunto en filas y mantiene `NUM_UNICO_IMPORTADOR` estable entre
    meses. Se eliminaron los `.txt` de la versión de archivo único
    (`importaciones-*-2007`, catálogo `1f9a9532`, 2026), que además renumera el
    importador por mes y omite algunas filas. Los `.rar` de ambas versiones
    siguen en `02_Datos/raw`.
  - Import 2017-02: el supuesto duplicado de la carpeta 2009 era en realidad
    `Import 2009-02` con nombre equivocado (`Feb 2017- Importaciones.txt`). Se
    renombró a `Feb 2009- Importaciones.txt`; queda un único archivo canónico
    para 2017-02.
- **Ausencia consciente de fuente cruda:** la única brecha real del rango es
  **Docs 2006-01**. El comprimido oficial
  `exportaciones-enero-2006-documentos-de-transporte.rar` contiene un archivo
  con el nombre de Documentos de Transporte pero con el mismo contenido
  (SHA-256 idéntico) que Bultos 2006-01; no existe fuente de Docs para ese
  mes. Se omite explícitamente y no se inventa una salida.
- **Ensayo del diccionario:** `Export/2026/dataset_transformado.csv` se
  renombró a `Export/2026/dataset_transformado_ensayo.csv`. No es una tabla
  mensual de fuente cruda y la auditoría lo excluye de huérfanos.

Resultado de la evaluación espejo posterior: 0 duplicados, 0 inconsistencias de
registro, 0 diferencias de esquema o filas, 0 archivos procesados huérfanos y 0
crudos sin clasificar. El detalle queda en
`02_Datos/processed/ServNacAduan/_evaluacion_espejo.{csv,md}`.


