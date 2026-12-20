FROM python:3.10-slim

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    r-base r-cran-dplyr r-cran-tidyr r-cran-ggplot2 r-cran-mass r-cran-survival \
    libgdal-dev gdal-bin && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir numpy scipy pandas pyarrow matplotlib statsmodels scikit-learn geopandas shapely pytest openpyxl requests

COPY . /app
CMD ["python", "-m", "pytest", "-v", "python/test_aquifer_conservation.py"]
