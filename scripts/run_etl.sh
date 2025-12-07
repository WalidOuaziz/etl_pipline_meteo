#!/bin/bash

##############################################################################
# Script d'orchestration complète du pipeline ETL
# Exécute extraction → transformation → chargement
##############################################################################

set -e

# Configuration
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPTS_DIR="$PROJECT_ROOT/scripts"
LOG_DIR="$PROJECT_ROOT/logs"
ENV_FILE="$PROJECT_ROOT/.env"

# Créer le répertoire de logs
mkdir -p "$LOG_DIR"

# Charger les variables d'environnement
if [ -f "$ENV_FILE" ]; then
    set -a
    source "$ENV_FILE"
    set +a
fi

# Couleurs
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
MAIN_LOG="$LOG_DIR/etl_run_${TIMESTAMP}.log"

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
    echo -e "\n${CYAN}$1${NC}" | tee -a "$MAIN_LOG"
    echo -e "${CYAN}$(printf '=%.0s' {1..50})${NC}" | tee -a "$MAIN_LOG"
}

print_banner() {
    cat << 'EOF' | tee "$MAIN_LOG"

╔══════════════════════════════════════════════════════════╗
║         Pipeline ETL Météorologique - Complet            ║
║              Extraction → Transformation → Chargement     ║
╚══════════════════════════════════════════════════════════╝

EOF
}

check_scripts() {
    log_info "Vérification des scripts disponibles..."
    
    scripts=(
        "$SCRIPTS_DIR/extract.sh"
        "$SCRIPTS_DIR/transform.sh"
        "$SCRIPTS_DIR/load.sh"
    )
    
    for script in "${scripts[@]}"; do
        if [ ! -f "$script" ]; then
            log_error "Script manquant: $script"
            return 1
        fi
        chmod +x "$script"
    done
    
    log_success "Tous les scripts sont disponibles"
    return 0
}

run_extraction() {
    log_step "[1/3] EXTRACTION DES DONNÉES"
    
    if bash "$SCRIPTS_DIR/extract.sh"; then
        log_success "Extraction complétée avec succès"
        return 0
    else
        log_error "Extraction échouée"
        return 1
    fi
}

run_transformation() {
    log_step "[2/3] TRANSFORMATION DES DONNÉES"
    
    if bash "$SCRIPTS_DIR/transform.sh"; then
        log_success "Transformation complétée avec succès"
        return 0
    else
        log_error "Transformation échouée"
        return 1
    fi
}

run_loading() {
    log_step "[3/3] CHARGEMENT DANS LA BASE DE DONNÉES"
    
    if bash "$SCRIPTS_DIR/load.sh"; then
        log_success "Chargement complété avec succès"
        return 0
    else
        log_error "Chargement échoué"
        return 1
    fi
}

generate_report() {
    local total_duration=$1
    
    log_step "RAPPORT D'EXÉCUTION"
    
    log_info "Pipeline complété le: $(date '+%d/%m/%Y à %H:%M:%S')"
    log_info "Durée totale: ${total_duration}s"
    log_info "Fichier log principal: $MAIN_LOG"
    
    # Compter les lignes de logs
    extract_log=$(find "$LOG_DIR" -name "extract_*.log" -newer "$MAIN_LOG" | head -1)
    transform_log=$(find "$LOG_DIR" -name "transform_*.log" -newer "$MAIN_LOG" | head -1)
    load_log=$(find "$LOG_DIR" -name "load_*.log" -newer "$MAIN_LOG" | head -1)
    
    [ -n "$extract_log" ] && log_info "  → Extraction: $extract_log"
    [ -n "$transform_log" ] && log_info "  → Transformation: $transform_log"
    [ -n "$load_log" ] && log_info "  → Chargement: $load_log"
    
    # Afficher un résumé des fichiers CSV
    log_info "\nFichiers traités:"
    if [ -d "$PROJECT_ROOT/data/processed" ]; then
        find "$PROJECT_ROOT/data/processed" -name "*.csv" -exec ls -lh {} \; | \
            awk '{print "  → " $9 " (" $5 ")"}' | tee -a "$MAIN_LOG"
    fi
}

cleanup_on_error() {
    log_error "\nNettoyage après erreur..."
    # Les données partielles ne sont pas supprimées automatiquement
    # pour permettre le débogage
    log_warning "Données partielles conservées pour débogage"
}

##############################################################################
# Exécution
##############################################################################

print_banner
log_info "Démarrage du pipeline ETL complet"
log_info "PID: $$"
log_info "Répertoire: $PROJECT_ROOT"

START_TIME=$(date +%s)

# Vérifier les scripts
if ! check_scripts; then
    log_error "Vérification des scripts échouée"
    exit 1
fi

# Mode verbeux optionnel
if [ "$VERBOSE" = "true" ] || [ "$1" = "-v" ] || [ "$1" = "--verbose" ]; then
    log_info "Mode verbeux activé"
    VERBOSE_FLAG="--verbose"
else
    VERBOSE_FLAG=""
fi

# Exécuter les étapes
if ! run_extraction; then
    log_error "Pipeline arrêté à l'étape d'extraction"
    cleanup_on_error
    exit 1
fi

if ! run_transformation; then
    log_error "Pipeline arrêté à l'étape de transformation"
    cleanup_on_error
    exit 1
fi

if ! run_loading; then
    log_error "Pipeline arrêté à l'étape de chargement"
    cleanup_on_error
    exit 1
fi

# Calcul de la durée totale
END_TIME=$(date +%s)
TOTAL_DURATION=$((END_TIME - START_TIME))

# Rapport final
generate_report "$TOTAL_DURATION"

# Message de succès
echo ""
log_success "╔════════════════════════════════════════════╗"
log_success "║  Pipeline ETL complété avec SUCCÈS! ✓     ║"
log_success "╚════════════════════════════════════════════╝"
echo ""

exit 0