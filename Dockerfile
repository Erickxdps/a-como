FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ACOMO_ESTATICOS_CON_HUELLA=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# Esta clave solo sirve para juntar los estaticos al construir; la real llega al arrancar.
RUN ACOMO_CLAVE=solo-para-construir python manage.py collectstatic --noinput \
    && useradd --system --no-create-home acomo
USER acomo

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import urllib.request as u; r=u.Request('http://127.0.0.1:8000/salud/',headers={'X-Forwarded-Proto':'https','Host':'localhost'}); u.urlopen(r,timeout=4)"
CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-"]
