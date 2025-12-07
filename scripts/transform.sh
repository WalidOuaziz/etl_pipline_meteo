#!/bin/bash

###############################################################################
# Script de transformation / nettoyage des données météo
###############################################################################

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_PATH="$PROJECT_ROOT/venv"
LOG_FILE="$PROJECT_ROOT/logs/transform_script.log"
CLEANER_SCRIPT="$PROJECT_ROOT/src/transform/cleaner.py"

# Couleurs
RED='\033[0;31m'; GREEN='\033[0;32m'; BLUE='\033[0;34m'; PURPLE='\033[0;35m'; CYAN='\033[0;36m'; NC='\033[0m'

log() { echo -e "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"; }
log_success() { log "${GREEN}✓ $1${NC}"; }
log_error() { log "${RED}✗ $1${NC}"; exit 1; }
log_step() { log "${PURPLE}▶ $1${NC}"; }
log_process() { log "${CYAN}• $1${NC}"; }

# Vérifier et activer l'environnement virtuel
log_step "Vérification de l'environnement..."
[ ! -d "$VENV_PATH" ] && log_error "Environnement virtuel non trouvé"
source "$VENV_PATH/bin/activate"
log_success "Environnement virtuel activé"

# Vérifier le script de nettoyage
[ ! -f "$CLEANER_SCRIPT" ] && log_error "Script de nettoyage non trouvé"

# Définir PYTHONPATH
export PYTHONPATH="${PROJECT_ROOT}/src:${PYTHONPATH}"

# Trouver le dernier fichier JSON extrait
JSON_FILES=($(ls -t "$PROJECT_ROOT/data/raw/weather_"*.json 2>/dev/null))
[ ${#JSON_FILES[@]} -eq 0 ] && log_error "Aucun fichier JSON trouvé pour transformation"
LATEST_JSON="${JSON_FILES[0]}"
JSON_BASENAME=$(basename "$LATEST_JSON")

# --- ÉTAPE 2 : NETTOYAGE ---
echo ""
log_step "════════════════════════════════"
log_step "ÉTAPE 2 : NETTOYAGE ET TRANSFORMATION"
log_step "════════════════════════════════"
echo ""

TRANSFORM_START_TIME=$(date +%s)
python3 "$CLEANER_SCRIPT" "$JSON_BASENAME"
TRANSFORM_END_TIME=$(date +%s)

TRANSFORM_DURATION=$((TRANSFORM_END_TIME - TRANSFORM_START_TIME))
log_success "Nettoyage terminé avec succès (durée: ${TRANSFORM_DURATION}s)"

# Vérifier les fichiers CSV générés
PROCESSED_FILES=($(ls -t "$PROJECT_ROOT/data/processed/"*.csv 2>/dev/null))
if [ ${#PROCESSED_FILES[@]} -eq 0 ]; then
    log_error "Aucun fichier CSV généré"
else
    for csv_file in "${PROCESSED_FILES[@]}"; do
        if [[ $csv_file == *"$(basename "$LATEST_JSON" .json)"* ]]; then
            CSV_BASENAME=$(basename "$csv_file")
            CSV_SIZE=$(du -h "$csv_file" | cut -f1)
            CSV_ROWS=$(wc -l < "$csv_file")
            log_process "Fichier transformé: $CSV_BASENAME ($CSV_SIZE, $CSV_ROWS lignes)"
        fi
    done
fi

echo ""
log_success "Transformation terminée !"
exit 0
