# Primero, instala el paquete en tu terminal:
# pip install chile-hub
#crea el json con las comunas de chile y el codigo unico territorial
from chile_hub import ChileHub
import json
from pathlib import Path

# Carga el DataFrame de comunas
hub = ChileHub()
df_comunas = hub.load_polars("comunas")

# Crea el diccionario "comuna": "codigo"
diccionario_comunas = dict(zip(df_comunas["nombre_comuna"], df_comunas["codigo_comuna"]))

# Define la ruta del archivo JSON donde se guardarán las comunas
ruta = Path(__file__).with_name("comunas.json")

#Crea el archivo json para las comunas
with open(ruta, "w", encoding="utf-8") as f:
    json.dump(diccionario_comunas, f, ensure_ascii=False, indent=4)


print(f"Total de comunas cargadas: {len(diccionario_comunas)}")
print(list(diccionario_comunas.items())[:5])  # Muestra las primeras 5 para verificar