FROM python:3.9-slim

WORKDIR /app

# Instalujemy zależności systemowe wymagane przez GDAL, Geopandas i Rasterio
# Bez tego instalacja bibliotek Pythonowych się wywali
RUN apt-get update && apt-get install -y \
    gdal-bin \
    libgdal-dev \
    g++ \
    gcc \
    && rm -rf /var/lib/apt/lists/*

ENV CPLUS_INCLUDE_PATH=/usr/include/gdal
ENV C_INCLUDE_PATH=/usr/include/gdal

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8501

# Komenda startowa
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0"]