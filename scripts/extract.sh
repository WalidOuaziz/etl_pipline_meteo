#!/bin/bash

###############################################################################
# Script d'extraction des données météo
###############################################################################

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_PATH="$PROJECT_ROOT/venv"
LOG_FILE="$PROJECT_ROOT/logs/extract_script.log"
EXTRACT_SCRIPT="$PROJECT_ROOT/src/extract/main.py"

# Couleurs
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
BLUE='\033[0;34m'; PURPLE='\033[0;35m'; CYAN='\033[0;36m'; NC='\033[0m'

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

# Vérifier le script d'extraction
[ ! -f "$EXTRACT_SCRIPT" ] && log_error "Script d'extraction non trouvé"

# Créer dossiers si nécessaire
mkdir -p "$PROJECT_ROOT/data/raw" "$PROJECT_ROOT/logs" "$PROJECT_ROOT/.cache"

# Définir PYTHONPATH
export PYTHONPATH="${PROJECT_ROOT}/src:${PYTHONPATH}"

# --- ÉTAPE 1 : EXTRACTION ---
echo ""
log_step "════════════════════════════════"
log_step "ÉTAPE 1 : EXTRACTION DES DONNÉES BRUTES"
log_step "════════════════════════════════"
echo ""

EXTRACT_START_TIME=$(date +%s)
python3 "$EXTRACT_SCRIPT"
EXTRACT_END_TIME=$(date +%s)

EXTRACT_DURATION=$((EXTRACT_END_TIME - EXTRACT_START_TIME))
log_success "Extraction terminée avec succès (durée: ${EXTRACT_DURATION}s)"

# Trouver le fichier JSON généré
JSON_FILES=($(ls -t "$PROJECT_ROOT/data/raw/weather_"*.json 2>/dev/null))
[ ${#JSON_FILES[@]} -eq 0 ] && log_error "Aucun fichier JSON généré"
LATEST_JSON="${JSON_FILES[0]}"
JSON_BASENAME=$(basename "$LATEST_JSON")
JSON_SIZE=$(du -h "$LATEST_JSON" | cut -f1)

log_process "Fichier extrait: $JSON_BASENAME ($JSON_SIZE)"

echo ""
log_success "Extraction terminée !"
exit 0
