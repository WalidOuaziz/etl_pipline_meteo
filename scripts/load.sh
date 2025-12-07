#!/bin/bash

##############################################################################
# Script de chargement des données CSV dans PostgreSQL
# Charge les données depuis data/processed/ vers la base de données
##############################################################################

set -e

# Configuration
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOG_DIR="$PROJECT_ROOT/logs"
DATA_DIR="${DATA_DIR:-$PROJECT_ROOT/data/processed}"
ENV_FILE="$PROJECT_ROOT/.env"

# Créer le répertoire de logs s'il n'existe pas
mkdir -p "$LOG_DIR"

# Charger les variables d'environnement
if [ -f "$ENV_FILE" ]; then
    set -a
    source "$ENV_FILE"
    set +a
else
    echo "⚠️  Fichier .env non trouvé. Utilisation des valeurs par défaut."
fi

# Exporter le mot de passe pour psql
export PGPASSWORD="${DB_PASSWORD:-postgres}"

# Couleurs pour l'affichage
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'

LOG_FILE="$LOG_DIR/load_$(date +%Y%m%d_%H%M%S).log"

##############################################################################
# Fonctions
##############################################################################

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1" | tee -a "$LOG_FILE"
}

log_success() {
    echo -e "${GREEN}[✓]${NC} $1" | tee -a "$LOG_FILE"
}

log_warning() {
    echo -e "${YELLOW}[⚠]${NC} $1" | tee -a "$LOG_FILE"
}

log_error() {
    echo -e "${RED}[✗]${NC} $1" | tee -a "$LOG_FILE"
}

print_header() {
    echo -e "\n${CYAN}╔════════════════════════════════════════╗${NC}" | tee -a "$LOG_FILE"
    echo -e "${CYAN}║ $1${NC}" | tee -a "$LOG_FILE"
    echo -e "${CYAN}╚════════════════════════════════════════╝${NC}\n" | tee -a "$LOG_FILE"
}

check_prerequisites() {
    log_info "Vérification des prérequis..."
    
    # Vérifier Python
    if ! command -v python3 &> /dev/null; then
        log_error "Python 3 n'est pas installé"
        return 1
    fi
    log_success "Python 3 trouvé: $(python3 --version)"
    
    # Vérifier les fichiers CSV
    if [ ! -d "$DATA_DIR" ]; then
        log_error "Répertoire de données non trouvé: $DATA_DIR"
        return 1
    fi
    log_success "Répertoire de données trouvé: $DATA_DIR"
    
    # Lister les fichiers CSV disponibles
    csv_count=$(find "$DATA_DIR" -name "*.csv" 2>/dev/null | wc -l)
    if [ "$csv_count" -eq 0 ]; then
        log_error "Aucun fichier CSV trouvé dans $DATA_DIR"
        return 1
    fi
    log_success "$csv_count fichiers CSV trouvés:"
    find "$DATA_DIR" -name "*.csv" -exec basename {} \; | sed 's/^/  → /' | tee -a "$LOG_FILE"
    
    return 0
}

test_db_connection() {
    log_info "Test de connexion à la base de données..."
    
    if [ -z "$DB_HOST" ] || [ -z "$DB_USER" ] || [ -z "$DB_NAME" ]; then
        log_error "Variables de base de données manquantes dans .env"
        log_info "Requises: DB_HOST, DB_USER, DB_NAME, DB_PASSWORD"
        return 1
    fi
    
    if psql -h "$DB_HOST" -U "$DB_USER" -d "$DB_NAME" -c "SELECT 1" &>/dev/null; then
        log_success "Connexion à PostgreSQL réussie"
        
        # Vérifier que les tables existent
        log_info "Vérification des tables..."
        table_count=$(psql -h "$DB_HOST" -U "$DB_USER" -d "$DB_NAME" -t -c \
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'meteo'" 2>/dev/null)
        
        if [ "$table_count" -lt 4 ]; then
            log_error "Les tables n'ont pas été créées. Exécutez d'abord: ./scripts/create_schema.sh"
            return 1
        fi
        log_success "Tables vérifiées ($table_count tables trouvées)"
        return 0
    else
        log_error "Impossible de se connecter à PostgreSQL"
        log_info "Vérifiez: DB_HOST, DB_USER, DB_NAME, DB_PASSWORD"
        return 1
    fi
}

run_python_loader() {
    log_info "Lancement du chargement des données..."
    
    cd "$PROJECT_ROOT"
    
    python3 << 'PYTHON_EOF'
import sys
import os
sys.path.insert(0, os.getcwd())

from src.load.postgres_loader import PostgresLoader
from src.utils.database import DatabaseManager
import logging

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

try:
    # Tester la connexion
    if not DatabaseManager.test_connection():
        print("✗ Erreur: Impossible de se connecter à la base de données")
        sys.exit(1)
    
    # Charger les données
    loader = PostgresLoader()
    data_dir = os.getenv('DATA_DIR', 'data/processed')
    
    print(f"\n📁 Répertoire de données: {data_dir}")
    print(f"📊 Taille de batch: {loader.batch_size}\n")
    
    if loader.load_all(data_dir):
        print("\n" + "="*50)
        print("✓ CHARGEMENT RÉUSSI!")
        print("="*50)
        print(f"\nStatistiques:")
        print(f"  • Villes chargées: {loader.stats['cities_inserted']}")
        print(f"  • Données horaires: {loader.stats['hourly_inserted']}")
        print(f"  • Données quotidiennes: {loader.stats['daily_inserted']}")
        print(f"  • Total: {loader.stats['cities_inserted'] + loader.stats['hourly_inserted'] + loader.stats['daily_inserted']} enregistrements")
        
        if loader.stats['errors']:
            print(f"\n⚠️  Erreurs rencontrées:")
            for error in loader.stats['errors']:
                print(f"  • {error[0]}: {error[1]}")
        
        print("="*50 + "\n")
        sys.exit(0)
    else:
        print("\n✗ Erreur lors du chargement")
        if loader.stats['errors']:
            print(f"\nErreurs:")
            for error in loader.stats['errors']:
                print(f"  • {error[0]}: {error[1]}")
        sys.exit(1)
        
except Exception as e:
    print(f"\n✗ Erreur fatale: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
finally:
    try:
        DatabaseManager().close_pool()
    except:
        pass
PYTHON_EOF
    
    return $?
}

cleanup_old_logs() {
    log_info "Nettoyage des anciens logs..."
    
    # Garder les 10 derniers logs
    find "$LOG_DIR" -name "load_*.log" -type f | sort -r | tail -n +11 | xargs rm -f 2>/dev/null || true
    
    log_success "Nettoyage des logs terminé"
}

print_summary() {
    print_header "Résumé de l'exécution"
    
    log_info "Configuration:"
    echo "  Hôte: $DB_HOST" | tee -a "$LOG_FILE"
    echo "  Base: $DB_NAME" | tee -a "$LOG_FILE"
    echo "  Données: $DATA_DIR" | tee -a "$LOG_FILE"
    echo "  Logs: $LOG_FILE" | tee -a "$LOG_FILE"
    
    if [ $1 -eq 0 ]; then
        log_success "Chargement complété avec succès!"
    else
        log_error "Chargement terminé avec des erreurs (code: $1)"
    fi
}

##############################################################################
# Exécution principale
##############################################################################

print_header "Chargement des données CSV → PostgreSQL"

log_info "Démarrage à $(date '+%Y-%m-%d %H:%M:%S')"
log_info "Fichier log: $LOG_FILE"

# Vérifier les prérequis
if ! check_prerequisites; then
    log_error "Vérification des prérequis échouée"
    print_summary 1
    exit 1
fi

# Tester la connexion à la BD
if ! test_db_connection; then
    log_error "Vérification de la base de données échouée"
    log_info "Exécutez d'abord: ./scripts/create_schema.sh"
    print_summary 1
    exit 1
fi

# Exécuter le chargement
if run_python_loader; then
    print_summary 0
    cleanup_old_logs
    log_success "Fin de l'exécution à $(date '+%Y-%m-%d %H:%M:%S')"
    exit 0
else
    print_summary 1
    log_error "Fin de l'exécution à $(date '+%Y-%m-%d %H:%M:%S')"
    exit 1
fi