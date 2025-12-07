#!/bin/bash

##############################################################################
# Script de pipeline ETL complet
# Exécute : Extraction → Transformation → Chargement → Nettoyage
##############################################################################

set -e

# Configuration
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPTS_DIR="$PROJECT_ROOT/scripts"
LOG_DIR="$PROJECT_ROOT/logs"
DATA_RAW="$PROJECT_ROOT/data/raw"
DATA_PROCESSED="$PROJECT_ROOT/data/processed"
ENV_FILE="$PROJECT_ROOT/.env"

# Créer répertoires
mkdir -p "$LOG_DIR"

# Charger les variables d'environnement
if [ -f "$ENV_FILE" ]; then
    set -a
    source "$ENV_FILE"
    set +a
fi

export PGPASSWORD="${DB_PASSWORD:-postgres}"

# Couleurs
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
PURPLE='\033[0;35m'
NC='\033[0m'

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
MAIN_LOG="$LOG_DIR/pipeline_${TIMESTAMP}.log"

##############################################################################
# Fonctions
##############################################################################

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1" | tee -a "$MAIN_LOG"
}

log_success() {
    echo -e "${GREEN}[✓]${NC} $1" | tee -a "$MAIN_LOG"
}

log_warning() {
    echo -e "${YELLOW}[⚠]${NC} $1" | tee -a "$MAIN_LOG"
}

log_error() {
    echo -e "${RED}[✗]${NC} $1" | tee -a "$MAIN_LOG"
}

log_step() {
    echo -e "\n${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}" | tee -a "$MAIN_LOG"
    echo -e "${CYAN}► $1${NC}" | tee -a "$MAIN_LOG"
    echo -e "${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}\n" | tee -a "$MAIN_LOG"
}

print_header() {
    cat << 'EOF' | tee "$MAIN_LOG"

╔══════════════════════════════════════════════════════════╗
║     Pipeline ETL Météorologique - Complet              ║
║  Extraction → Transformation → Chargement → Nettoyage  ║
╚══════════════════════════════════════════════════════════╝

EOF
}

count_files() {
    local dir=$1
    local pattern=$2
    [ -d "$dir" ] && find "$dir" -name "$pattern" 2>/dev/null | wc -l || echo 0
}

##############################################################################
# Exécution principale
##############################################################################

print_header

log_info "Démarrage du pipeline à $(date '+%Y-%m-%d %H:%M:%S')"
log_info "Fichier log: $MAIN_LOG"

START_TIME=$(date +%s)

# ==========================
# ÉTAPE 1 : EXTRACTION
# ==========================

log_step "ÉTAPE 1 : EXTRACTION DES DONNÉES"

json_before=$(count_files "$DATA_RAW" "weather_*.json")
log_info "Fichiers JSON avant: $json_before"

if bash "$SCRIPTS_DIR/extract.sh" >> "$MAIN_LOG" 2>&1; then
    log_success "✓ Extraction réussie"
    json_after=$(count_files "$DATA_RAW" "weather_*.json")
    json_added=$((json_after - json_before))
    log_info "Fichiers JSON créés: $json_added"
else
    log_error "✗ Extraction échouée"
    exit 1
fi

# ==========================
# ÉTAPE 2 : TRANSFORMATION
# ==========================

log_step "ÉTAPE 2 : TRANSFORMATION ET NETTOYAGE"

csv_before=$(count_files "$DATA_PROCESSED" "weather_*.csv")
log_info "Fichiers CSV avant: $csv_before"

if bash "$SCRIPTS_DIR/transform.sh" >> "$MAIN_LOG" 2>&1; then
    log_success "✓ Transformation réussie"
    csv_after=$(count_files "$DATA_PROCESSED" "weather_*.csv")
    csv_added=$((csv_after - csv_before))
    log_info "Fichiers CSV créés: $csv_added"
else
    log_error "✗ Transformation échouée"
    exit 1
fi

# ==========================
# ÉTAPE 3 : CHARGEMENT
# ==========================

log_step "ÉTAPE 3 : CHARGEMENT DANS LA BASE DE DONNÉES"

if bash "$SCRIPTS_DIR/load.sh" >> "$MAIN_LOG" 2>&1; then
    log_success "✓ Chargement réussi"
else
    log_error "✗ Chargement échoué"
    exit 1
fi

# ==========================
# ÉTAPE 4 : NETTOYAGE
# ==========================

log_step "ÉTAPE 4 : NETTOYAGE DES FICHIERS TEMPORAIRES"

log_info "Suppression des fichiers JSON..."
json_count=$(count_files "$DATA_RAW" "weather_*.json")
if [ "$json_count" -gt 0 ]; then
    find "$DATA_RAW" -name "weather_*.json" -type f -delete
    log_success "✓ $json_count fichiers JSON supprimés"
else
    log_warning "⚠ Aucun fichier JSON à supprimer"
fi

log_info "Suppression des fichiers CSV..."
csv_count=$(count_files "$DATA_PROCESSED" "weather_*.csv")
if [ "$csv_count" -gt 0 ]; then
    find "$DATA_PROCESSED" -name "weather_*.csv" -type f -delete
    log_success "✓ $csv_count fichiers CSV supprimés"
else
    log_warning "⚠ Aucun fichier CSV à supprimer"
fi

# ==========================
# RÉSUMÉ FINAL
# ==========================

log_step "RÉSUMÉ FINAL"

END_TIME=$(date +%s)
TOTAL_DURATION=$((END_TIME - START_TIME))

log_success "╔════════════════════════════════════════╗"
log_success "║  PIPELINE COMPLÉTÉ AVEC SUCCÈS! ✓     ║"
log_success "╚════════════════════════════════════════╝"

log_info "Configuration:"
echo "  Base de données: ${DB_NAME:-meteo_db}" | tee -a "$MAIN_LOG"
echo "  Hôte: ${DB_HOST:-localhost}" | tee -a "$MAIN_LOG"
echo "  Répertoire brut: $DATA_RAW" | tee -a "$MAIN_LOG"
echo "  Répertoire traité: $DATA_PROCESSED" | tee -a "$MAIN_LOG"

log_info "Durée totale: ${TOTAL_DURATION}s ($(($TOTAL_DURATION / 60))m $(($TOTAL_DURATION % 60))s)"
log_info "Log complet: $MAIN_LOG"

echo ""
log_success "Pipeline terminé à $(date '+%Y-%m-%d %H:%M:%S')"

exit 0