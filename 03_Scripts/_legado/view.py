from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
CSV = (RAIZ / "02_Datos" / "processed" / "ServNacAduan" / "Export"
       / "2003" / "exportacion_2003_01_enero.csv")

df = pd.read_csv(CSV)
print("-----------------------------")
print(df.head(5))