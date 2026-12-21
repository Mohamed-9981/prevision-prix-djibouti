# Image Docker de l'application Prix Djibouti (etape 4).
#
# A construire depuis le dossier du PROJET (celui qui contient donnees\ et application\) :
#     docker build -t prix-djibouti -f application\Dockerfile .
# Puis lancer :
#     docker run -p 8000:8000 prix-djibouti
# et ouvrir http://127.0.0.1:8000

# 1. Partir de Python 3.12 (Linux leger), comme l'environnement de reference
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /projet/application

# 2. Installer les versions figees (copie a part pour profiter du cache Docker)
COPY application/requirements.txt .
RUN pip install -r requirements.txt

# 3. Copier les donnees de la Banque mondiale et le code
COPY donnees/DJI_RTFP_mkt_2008_2026-12-14.csv /projet/donnees/
COPY application/ .

# 4. et 5. Lancer le pipeline (contrat, entrainement, previsions, manifeste)
#    puis les tests. Si une etape echoue, l'image n'est pas construite.
RUN python lancer_pipeline.py && python -m pytest -q tests

# 6. Demarrer l'application sur le port 8000
EXPOSE 8000
CMD ["uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000"]
