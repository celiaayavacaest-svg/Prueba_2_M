import pandas as pd
import streamlit as st
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import io

# =========================
# CONFIGURACIÓN
# =========================
st.set_page_config(page_title="Dashboard de Ventas", layout="wide")
st.title("📊 Dashboard de Ventas - fact_ventas")

# =========================
# CARGA DE DATOS
# =========================
# El CSV usa ; como separador (formato exportado desde Excel/Sistema)
df_original = pd.read_csv("fact_ventas.csv", sep=";")

# =========================
# CONEXIÓN MYSQL
# =========================
#conexion = mysql.connector.connect(
#    host="localhost",
#    user="root",
#    password="isa123",
#   database="bd_lavadora"
#)

#df_base = pd.read_sql("SELECT * FROM ventas", con=conexion)

# Usamos session_state para que la limpieza/transformación hecha en una
# pestaña se conserve al navegar a las demás (Streamlit re-ejecuta el
# script completo cada vez que cambias de opción en el menú).
if "df" not in st.session_state:
    st.session_state.df = df_original.copy()

df = st.session_state.df

# =========================
# MENÚ LATERAL (ESTILO POWER BI)
# =========================
menu = st.sidebar.selectbox(
    "📌 Menú de Navegación",
    [
        "📂 Exploración de Datos",
        "🧹 Limpieza de Datos",
        "🔄 Transformación de Datos",
        "📊 Visualización",
        "📦 Dataset Final",
        "⬇️ Exportar Datos",
    ],
)

st.sidebar.markdown("---")
if st.sidebar.button("♻️ Reiniciar dataset"):
    st.session_state.df = df_original.copy()
    st.rerun()

# =========================================================
# 📂 EXPLORACIÓN DE DATOS
# =========================================================
if menu == "📂 Exploración de Datos":

    st.header("Exploración de Datos")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Filas", df.shape[0])
    col2.metric("Columnas", df.shape[1])
    col3.metric("Nulos totales", int(df.isnull().sum().sum()))
    col4.metric("Duplicados", int(df.duplicated().sum()))

    st.dataframe(df, use_container_width=True)

    st.subheader("Primeras filas")
    st.dataframe(df.head())

    st.subheader("Últimas filas")
    st.dataframe(df.tail())

    st.subheader("Info del DataFrame")
    buffer = io.StringIO()
    df.info(buf=buffer)
    st.text(buffer.getvalue())

    st.subheader("Estadísticas descriptivas (numéricas)")
    st.dataframe(df.describe())

    st.subheader("Valores nulos por columna")
    st.write(df.isnull().sum())

    st.subheader("Filas duplicadas")
    st.write(f"Total de duplicados: {df.duplicated().sum()}")

    st.subheader("Tipos de datos")
    st.dataframe(df.dtypes.astype(str).rename("tipo"))

    st.subheader("Categorías de producto disponibles")
    st.write(sorted(df["categoria"].dropna().unique().tolist()))

# =========================================================
# 🧹 LIMPIEZA DE DATOS
# =========================================================
elif menu == "🧹 Limpieza de Datos":

    st.header("Limpieza de Datos")
    st.caption(
        "Cada paso se aplica sobre el dataset y queda guardado para las "
        "demás pestañas. Usa 'Reiniciar dataset' en la barra lateral para "
        "volver a los datos originales."
    )

    # 1) Quitar espacios extra en columnas de texto
    st.subheader("1) Limpiar espacios en columnas de texto")
    text_cols = ["cliente", "producto", "categoria", "tipo_pago"]
    for c in text_cols:
        df[c] = df[c].astype(str).str.strip()
        df[c] = df[c].str.replace(r"\s+", " ", regex=True)
    st.success("Espacios dobles y extremos eliminados en: " + ", ".join(text_cols))
    st.dataframe(df.head())

    # 2) Convertir fecha_venta a datetime real
    st.subheader("2) Convertir 'fecha_venta' a formato fecha")
    if not pd.api.types.is_datetime64_any_dtype(df["fecha_venta"]):
        df["fecha_venta"] = pd.to_datetime(
            df["fecha_venta"], format="%d/%m/%Y", errors="coerce"
        )
    fechas_invalidas = df["fecha_venta"].isnull().sum()
    st.write(f"Fechas que no se pudieron convertir: {fechas_invalidas}")
    st.dataframe(df[["fecha_venta"]].head())

    # 3) Eliminar duplicados exactos
    st.subheader("3) Eliminar filas duplicadas")
    antes = df.shape[0]
    df = df.drop_duplicates()
    st.write(f"Filas antes: {antes} → Filas después: {df.shape[0]}")

    # 4) Revisar y tratar cantidades / precios inválidos
    st.subheader("4) Validar cantidad, pvp y total")
    invalidos = df[(df["cantidad"] <= 0) | (df["pvp"] <= 0) | (df["total"] <= 0)]
    st.write(f"Filas con cantidad, pvp o total <= 0: {invalidos.shape[0]}")
    df = df[(df["cantidad"] > 0) & (df["pvp"] > 0) & (df["total"] > 0)]
    st.dataframe(df.describe())

    # 5) Verificar consistencia total = cantidad * pvp
    st.subheader("5) Verificar consistencia: cantidad × pvp vs total")
    df["diferencia_total"] = (df["cantidad"] * df["pvp"] - df["total"]).abs()
    inconsistentes = (df["diferencia_total"] > 0.05).sum()
    st.write(
        f"Filas donde 'total' no coincide con cantidad×pvp "
        f"(diferencia > $0.05, posibles descuentos/redondeos): {inconsistentes}"
    )
    st.dataframe(df[["cantidad", "pvp", "total", "diferencia_total"]].head())

    # 6) Normalizar mayúsculas en categoria y producto
    st.subheader("6) Normalizar texto (mayúsculas) en categoría")
    df["categoria"] = df["categoria"].str.upper()
    st.write(sorted(df["categoria"].unique().tolist()))

    st.session_state.df = df
    st.subheader("Dataset limpio")
    st.dataframe(df, use_container_width=True)

# =========================================================
# 🔄 TRANSFORMACIÓN DE DATOS
# =========================================================
elif menu == "🔄 Transformación de Datos":

    st.header("Transformación de Datos")
    st.caption(
        "Si aún no pasaste por '🧹 Limpieza de Datos', te recomendamos "
        "hacerlo primero para tener fechas y montos correctos."
    )

    # Asegurar tipos correctos por si el usuario entra directo aquí
    if not pd.api.types.is_datetime64_any_dtype(df["fecha_venta"]):
        df["fecha_venta"] = pd.to_datetime(
            df["fecha_venta"], format="%d/%m/%Y", errors="coerce"
        )

    # ------------------------
    # Descomposición de fecha
    # ------------------------
    st.subheader("Descomposición de la fecha")
    df["anio"] = df["fecha_venta"].dt.year
    df["mes"] = df["fecha_venta"].dt.month
    df["dia_semana"] = df["fecha_venta"].dt.day_name()
    st.dataframe(df[["fecha_venta", "anio", "mes", "dia_semana"]].head())

    # ------------------------
    # Métricas por venta
    # ------------------------
    st.subheader("Métricas derivadas por línea de venta")
    df["precio_unitario_real"] = df["total"] / df["cantidad"]
    df["margen_pct"] = np.where(
        df["total"] > 0, (df["utilidad"] / df["total"]) * 100, 0
    )
    st.dataframe(df[["cantidad", "pvp", "total", "precio_unitario_real", "utilidad", "margen_pct"]].head())

    # ------------------------
    # Normalización de 'total'
    # ------------------------
    st.subheader("Normalización Min-Max de 'total'")
    df["total_norm"] = (df["total"] - df["total"].min()) / (
        df["total"].max() - df["total"].min()
    )

    # ------------------------
    # Z-score de 'total'
    # ------------------------
    st.subheader("Z-score de 'total'")
    df["total_z"] = (df["total"] - df["total"].mean()) / df["total"].std()

    # ------------------------
    # Transformación logarítmica
    # ------------------------
    st.subheader("Transformación logarítmica de 'total' (log1p)")
    df["total_log"] = np.log1p(df["total"])

    st.dataframe(df[["total", "total_norm", "total_z", "total_log"]].head())

    # ------------------------
    # Binning: tamaño de venta
    # ------------------------
    st.subheader("Categorización de ventas por monto (Binning)")
    df["tamano_venta"] = pd.cut(
        df["total"],
        bins=[0, 20, 60, np.inf],
        labels=["Bajo", "Medio", "Alto"],
    )
    st.dataframe(df[["total", "tamano_venta"]].head())
    st.bar_chart(df["tamano_venta"].value_counts())

    st.session_state.df = df
    st.subheader("Dataset transformado")
    st.dataframe(df, use_container_width=True)

# =========================================================
# 📊 VISUALIZACIÓN
# =========================================================
elif menu == "📊 Visualización":

    st.header("Visualización de Datos")

    if not pd.api.types.is_datetime64_any_dtype(df["fecha_venta"]):
        df["fecha_venta"] = pd.to_datetime(
            df["fecha_venta"], format="%d/%m/%Y", errors="coerce"
        )

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Distribución del monto de venta ('total')")
        fig, ax = plt.subplots()
        ax.hist(df["total"].dropna(), bins=20, color="#4C72B0")
        ax.set_xlabel("total ($)")
        ax.set_ylabel("frecuencia")
        st.pyplot(fig)

    with col2:
        st.subheader("Outliers en 'total'")
        fig, ax = plt.subplots()
        sns.boxplot(x=df["total"], ax=ax, color="#DD8452")
        st.pyplot(fig)

    st.subheader("Ventas totales por categoría de producto")
    ventas_categoria = df.groupby("categoria")["total"].sum().sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(10, 5))
    ventas_categoria.plot(kind="bar", ax=ax, color="#55A868")
    ax.set_ylabel("Total vendido ($)")
    plt.xticks(rotation=75)
    st.pyplot(fig)

    st.subheader("Top 10 productos por monto vendido")
    top_productos = (
        df.groupby("producto")["total"].sum().sort_values(ascending=False).head(10)
    )
    fig, ax = plt.subplots(figsize=(10, 5))
    top_productos.plot(kind="barh", ax=ax, color="#C44E52")
    ax.invert_yaxis()
    ax.set_xlabel("Total vendido ($)")
    st.pyplot(fig)

    st.subheader("Evolución de ventas en el tiempo")
    ventas_fecha = df.dropna(subset=["fecha_venta"]).groupby(
        df["fecha_venta"].dt.to_period("M")
    )["total"].sum()
    ventas_fecha.index = ventas_fecha.index.astype(str)
    fig, ax = plt.subplots(figsize=(10, 4))
    ventas_fecha.plot(kind="line", marker="o", ax=ax, color="#8172B2")
    ax.set_ylabel("Total vendido ($)")
    ax.set_xlabel("Mes")
    st.pyplot(fig)

    st.subheader("Top 10 clientes por monto comprado")
    top_clientes = (
        df.groupby("cliente")["total"].sum().sort_values(ascending=False).head(10)
    )
    st.dataframe(top_clientes.rename("total comprado"))

# =========================================================
# 📦 DATASET FINAL
# =========================================================
elif menu == "📦 Dataset Final":

    st.header("Dataset Final Procesado")
    st.caption(
        "Este es el dataset resultante de las transformaciones aplicadas "
        "en las pestañas anteriores (si no las visitaste, se muestran los "
        "datos originales)."
    )

    st.dataframe(df, use_container_width=True)

    st.subheader("Estadísticas finales")
    st.dataframe(df.describe())

# =========================================================
# ⬇️ EXPORTAR DATOS
# =========================================================
elif menu == "⬇️ Exportar Datos":

    st.header("Descarga de Datos Procesados")

    csv = df.to_csv(index=False).encode("utf-8")

    st.download_button(
        "⬇️ Descargar CSV",
        data=csv,
        file_name="ventas_procesadas.csv",
        mime="text/csv",
    )

    st.dataframe(df.head(20), use_container_width=True)