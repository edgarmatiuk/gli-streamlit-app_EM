import streamlit as st
import geopandas as gpd
import rasterio
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from rasterstats import zonal_stats
from rasterio.plot import show
import tempfile
import os

st.set_page_config(page_title="Analiza GLI", layout="centered")

st.title("🛰️ Analiza Geoprzestrzenna: Raster + Wektor")
st.markdown("""
Aplikacja realizuje zadanie:
1. Obliczenie indeksu spektralnego GLI.
2. Obliczenie statystyk strefowych dla danych wektorowych z GeoJSON.
""")


# FUNKCJE POMOCNICZE
def save_uploaded_file(uploaded_file):
    """Zapisuje przesłany plik tymczasowo, aby biblioteki mogły go otworzyć ze ścieżki."""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=f"_{uploaded_file.name}") as tmp_file:
            tmp_file.write(uploaded_file.getvalue())
            return tmp_file.name
    except Exception as e:
        st.error(f"Błąd zapisu pliku: {e}")
        return None


def calculate_gli(red_path, green_path, blue_path):
    with rasterio.open(red_path) as red_src, rasterio.open(green_path) as green_src, rasterio.open(
            blue_path) as blue_src:
        red = red_src.read(1).astype('float32')
        green = green_src.read(1).astype('float32')
        blue = blue_src.read(1).astype('float32')

        denom = (2 * green) + red + blue

        # Obliczenie GLI
        gli = np.divide((2 * green) - red - blue, denom, out=np.zeros_like(denom), where=denom != 0)

        mask = (denom == 0) | (red == 0)
        gli[mask] = np.nan

        profile = red_src.profile
        transform = red_src.transform
        return gli, profile, transform


# INTERFEJS UŻYTKOWNIKA

st.header("1. Wczytaj dane")

col1, col2 = st.columns(2)
with col1:
    st.subheader("Dane Rastrowe (Sentinel-2)")

    blue_file = st.file_uploader("Wgraj pasmo NIEBIESKIE B02", type=['tif', 'tiff'])
    green_file = st.file_uploader("Wgraj pasmo ZIELONE B03", type=['tif', 'tiff'])
    red_file = st.file_uploader("Wgraj pasmo CZERWONE B04", type=['tif', 'tiff'])

with col2:
    st.subheader("Dane Wektorowe")
    vector_file = st.file_uploader("Wgraj plik GeoJSON", type=['geojson', 'json'])

# LOGIKA Aplikacji

if red_file and green_file and blue_file and vector_file:
    st.header("2. Przetwarzanie")

    # Zapis plików tymczasowych
    red_path = save_uploaded_file(red_file)
    green_path = save_uploaded_file(green_file)
    blue_path = save_uploaded_file(blue_file)
    vector_path = save_uploaded_file(vector_file)

    # 1. Obliczenie GLI
    with st.spinner("Obliczam indeks GLI..."):
        gli, profile, transform = calculate_gli(red_path, green_path, blue_path)

    # Obliczamy dynamiczne zakresy, żeby usunąć wpływ ekstremalnych pikseli
    vmin_auto = np.nanpercentile(gli, 2)
    vmax_auto = np.nanpercentile(gli, 98)

    # Wizualizacja GLI
    fig, ax = plt.subplots(figsize=(10, 6))
    im = ax.imshow(gli, cmap='RdYlGn', vmin=-1, vmax=1)
    plt.colorbar(im, label='GLI')
    st.pyplot(fig)

    # 2. Obsługa Wektora (GeoPandas)
    st.info("Wczytuję dane wektorowe i obliczam statystyki...")
    gdf = gpd.read_file(vector_path)

    # Pobieramy CRS z rastra
    with rasterio.open(red_path) as src:
        raster_crs = src.crs

    # Jeśli układy są różne, reprojektujemy wektor
    if gdf.crs != raster_crs:
        st.warning(f"Reprojekcja wektora z {gdf.crs} do {raster_crs}")
        gdf = gdf.to_crs(raster_crs)

    # 3. Statystyki strefowe (Rasterstats)

    stats = zonal_stats(
        gdf,
        gli,
        affine=transform,
        stats=['count', 'min', 'max', 'mean'],
        nodata=np.nan
    )


    stats_df = gpd.GeoDataFrame(stats)
    gdf_result = gdf.join(stats_df)

    st.header("3. Wyniki")
    st.write("Tabela atrybutów z obliczonymi statystykami (kolumna 'mean'):")
    st.dataframe(gdf_result.drop(columns='geometry'))

    # Mapa z wynikami
    st.write("Mapa: Raster GLI + Obszary + Średnia wartość")
    fig2, ax2 = plt.subplots(figsize=(12, 12))
    show(gli, transform=transform, ax=ax2, cmap='RdYlGn', vmin=-1, vmax=1)
    gdf_result.plot(ax=ax2, facecolor='none', edgecolor='black', linewidth=1)
    # C. Dodanie etykiet z wartością średnią
    for idx, row in gdf_result.iterrows():
        centroid = row.geometry.centroid
        text_label = f"{row['mean']:.3f}"

        # Wstawiamy tekst na wykres
        txt = ax2.annotate(
            text_label,
            xy=(centroid.x, centroid.y),  # Punkt zakotwiczenia
            xytext=(0, 15),  # Przesunięcie: 0 w bok, 15 w górę
            textcoords="offset points",  # Jednostka przesunięcia
            fontsize=11,
            color='white',
            ha='center',
            va='bottom',
            fontweight='bold'
        )
        # Dodajemy czarną obwódkę do tekstu, żeby był widoczny na każdym tle
        txt.set_path_effects([pe.withStroke(linewidth=3, foreground="black")])

    ax2.set_title("Wartość średnia GLI dla zdefiniowanych obszarów")
    st.pyplot(fig2)

    os.remove(red_path)
    os.remove(green_path)
    os.remove(blue_path)
    os.remove(vector_path)

else:
    st.info("Wgraj wszystkie wymagane pliki, aby rozpocząć analizę.")