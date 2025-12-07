#!/bin/bash
# scripts/setup.sh
# Script simple d'installation à partir de requirements.txt

set -e  # Arrêter en cas d'erreur

echo "========================================="
echo "  Installation des dépendances Python"
echo "========================================="
echo ""

# Vérifier si requirements.txt existe
if [ ! -f "requirements.txt" ]; then
    echo "❌ ERREUR: Le fichier requirements.txt n'existe pas"
    echo "Création d'un fichier requirements.txt minimal..."
    
    cat > requirements.txt << EOF
# Dépendances minimales pour le projet ETL météo
requests
pandas
numpy
psycopg2-binary
fastapi
uvicorn[standard]
pydantic
python-dotenv
PyYAML
openmeteo-requests
requests-cache
retry-requests
python-json-logger
python-dateutil
pytz
EOF
    
    echo "✅ Fichier requirements.txt créé"
fi

# Vérifier Python3
if ! command -v python3 &> /dev/null; then
    echo "❌ ERREUR: Python3 n'est pas installé"
    exit 1
fi

echo "✅ Python3 est installé"

# Vérifier/Créer l'environnement virtuel
if [ ! -d "venv" ]; then
    echo "Création de l'environnement virtuel..."
    python3 -m venv venv
    echo "✅ Environnement virtuel créé"
else
    echo "✅ Environnement virtuel existe déjà"
fi

# Activer l'environnement virtuel
echo "Activation de l'environnement virtuel..."
source venv/bin/activate

# Mettre à jour pip
echo "Mise à jour de pip..."
python -m pip install --upgrade pip

# Installer les dépendances
echo "Installation des dépendances depuis requirements.txt..."
pip install -r requirements.txt

echo ""
echo "========================================="
echo "✅ Installation terminée avec succès !"
echo "========================================="
echo ""
echo "Pour activer l'environnement virtuel :"
echo "source venv/bin/activate"
echo ""
echo "Pour vérifier l'installation :"
echo "pip list"
echo ""