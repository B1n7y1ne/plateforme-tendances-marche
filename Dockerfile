FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR=/tmp/matplotlib \
    TENDANCES_HOTE=0.0.0.0
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py config.json ./
COPY moteur moteur
COPY api api
COPY donnees donnees
COPY interface/dist interface/dist
RUN useradd --create-home application && mkdir -p sorties journaux \
    && chown -R application donnees sorties journaux
USER application
EXPOSE 8024
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8024/api/sante', timeout=4)"
CMD ["python", "main.py", "web", "--sans-navigateur"]
