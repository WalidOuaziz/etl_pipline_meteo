#!/bin/bash

##############################################################################
# Script de création du schéma PostgreSQL étape par étape
# Crée la base de données et toutes les tables nécessaires
##############################################################################

set -e

# Configuration
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SQL_DIR="$PROJECT_ROOT/sql"
ENV_FILE="$PROJECT_ROOT/.env"

# Couleurs
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'

# Charger les variables d'environnement
if [ -f "$ENV_FILE" ]; then
    set -a
    source "$ENV_FILE"
    set +a
else
    echo "⚠️  Fichier .env non trouvé. Utilisation des valeurs par défaut."
fi

# Valeurs par défaut
DB_HOST="${DB_HOST:-localhost}"
DB_PORT="${DB_PORT:-5432}"
DB_NAME="${DB_NAME:-meteo_db}"
DB_USER="${DB_USER:-postgres}"
DB_PASSWORD="${DB_PASSWORD:-postgres}"

# Exporter la variable d'environnement pour psql
export PGPASSWORD="$DB_PASSWORD"

##############################################################################
# Fonctions
##############################################################################

print_header() {
    echo -e "\n${CYAN}╔════════════════════════════════════════╗${NC}"
    echo -e "${CYAN}║  Création du schéma PostgreSQL - ETL   ║${NC}"
    echo -e "${CYAN}╚════════════════════════════════════════╝${NC}\n"
}

print_step() {
    echo -e "\n${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${BLUE}► $1${NC}"
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
}

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[✓]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[⚠]${NC} $1"
}

log_error() {
    echo -e "${RED}[✗]${NC} $1"
}

##############################################################################
# Étape 1: Vérifier les prérequis
##############################################################################

step_check_prerequisites() {
    print_step "Étape 1: Vérification des prérequis"
    
    # Vérifier psql
    if ! command -v psql &> /dev/null; then
        log_error "psql n'est pas installé"
        return 1
    fi
    log_success "psql trouvé: $(psql --version)"
    
    # Vérifier les fichiers SQL
    if [ ! -d "$SQL_DIR" ]; then
        log_error "Répertoire sql non trouvé: $SQL_DIR"
        return 1
    fi
    log_success "Répertoire sql trouvé"
    
    # Lister les fichiers SQL
    log_info "Fichiers SQL disponibles:"
    ls -1 "$SQL_DIR"/*.sql 2>/dev/null | while read f; do
        echo "  → $(basename $f)"
    done
    
    return 0
}

##############################################################################
# Étape 2: Tester la connexion
##############################################################################

step_test_connection() {
    print_step "Étape 2: Test de connexion à PostgreSQL"
    
    log_info "Paramètres de connexion:"
    echo "  Hôte: $DB_HOST"
    echo "  Port: $DB_PORT"
    echo "  Utilisateur: $DB_USER"
    echo "  Base de données: $DB_NAME"
    
    if psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "postgres" -c "SELECT 1" &>/dev/null; then
        log_success "Connexion à PostgreSQL réussie"
        return 0
    else
        log_error "Impossible de se connecter à PostgreSQL"
        log_info "Vérifiez:"
        echo "  1. PostgreSQL est en cours d'exécution"
        echo "  2. Les paramètres DB_HOST, DB_PORT, DB_USER sont corrects"
        echo "  3. Le mot de passe PostgreSQL"
        return 1
    fi
}

##############################################################################
# Étape 3: Créer la base de données
##############################################################################

step_create_database() {
    print_step "Étape 3: Création de la base de données"
    
    # Vérifier si la base existe déjà
    if psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "postgres" -lqt | cut -d \| -f 1 | grep -qw "$DB_NAME"; then
        log_warning "Base de données '$DB_NAME' existe déjà"
        read -p "Voulez-vous la supprimer et la recréer? (y/n) " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            log_info "Suppression de la base de données '$DB_NAME'..."
            psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "postgres" -c "DROP DATABASE IF EXISTS $DB_NAME;" 2>/dev/null
            log_success "Base de données supprimée"
        else
            log_info "Utilisation de la base existante"
            return 0
        fi
    fi
    
    # Créer la base de données
    log_info "Création de la base de données '$DB_NAME'..."
    if psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "postgres" -c "CREATE DATABASE $DB_NAME;" 2>/dev/null; then
        log_success "Base de données '$DB_NAME' créée"
        return 0
    else
        log_error "Erreur lors de la création de la base de données"
        return 1
    fi
}

##############################################################################
# Étape 4: Créer le schéma
##############################################################################

step_create_schema() {
    print_step "Étape 4: Création du schéma des tables"
    
    if [ ! -f "$SQL_DIR/schema.sql" ]; then
        log_error "Fichier schema.sql non trouvé: $SQL_DIR/schema.sql"
        return 1
    fi
    
    log_info "Exécution de $SQL_DIR/schema.sql..."
    
    if psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -f "$SQL_DIR/schema.sql" 2>&1; then
        log_success "Schéma créé avec succès"
        return 0
    else
        log_error "Erreur lors de la création du schéma"
        return 1
    fi
}

##############################################################################
# Étape 5: Créer les index
##############################################################################

step_create_indexes() {
    print_step "Étape 5: Création des index"
    
    if [ ! -f "$SQL_DIR/indexes.sql" ]; then
        log_warning "Fichier indexes.sql non trouvé: $SQL_DIR/indexes.sql"
        return 0
    fi
    
    log_info "Exécution de $SQL_DIR/indexes.sql..."
    
    if psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -f "$SQL_DIR/indexes.sql" 2>&1; then
        log_success "Index créés avec succès"
        return 0
    else
        log_error "Erreur lors de la création des index"
        return 1
    fi
}

##############################################################################
# Étape 6: Vérifier les tables créées
##############################################################################

step_verify_tables() {
    print_step "Étape 6: Vérification des tables créées"
    
    log_info "Tables du schéma meteo:"
    
    tables=$(psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -t -c "
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'meteo'
        ORDER BY table_name;
    " 2>/dev/null)
    
    if [ -z "$tables" ]; then
        log_error "Aucune table trouvée dans le schéma meteo"
        return 1
    fi
    
    echo "$tables" | while read table; do
        if [ ! -z "$table" ]; then
            count=$(psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -t -c "SELECT COUNT(*) FROM meteo.$table;" 2>/dev/null)
            echo "  ✓ meteo.$table ($count lignes)"
        fi
    done
    
    log_success "Tables vérifiées"
    return 0
}

##############################################################################
# Étape 7: Afficher le résumé
##############################################################################

step_summary() {
    print_step "Étape 7: Résumé"
    
    echo -e "${GREEN}Schéma créé avec succès!${NC}\n"
    
    log_info "Configuration finale:"
    echo "  Base de données: $DB_NAME"
    echo "  Hôte: $DB_HOST:$DB_PORT"
    echo "  Utilisateur: $DB_USER"
    echo "  Schéma: meteo"
    
    echo ""
    log_info "Prochaines étapes:"
    echo "  1. Vérifier les données: psql -h $DB_HOST -U $DB_USER -d $DB_NAME"
    echo "  2. Lancer le chargement: ./scripts/load.sh"
    echo "  3. Vérifier les données chargées:"
    echo "     SELECT COUNT(*) FROM meteo.cities;"
    echo "     SELECT COUNT(*) FROM meteo.weather_hourly;"
    echo "     SELECT COUNT(*) FROM meteo.weather_daily;"
    
    echo ""
    log_success "Configuration terminée!"
}

##############################################################################
# Exécution principale
##############################################################################

main() {
    print_header
    
    # Exécuter les étapes
    if ! step_check_prerequisites; then
        log_error "Vérification des prérequis échouée"
        exit 1
    fi
    
    if ! step_test_connection; then
        log_error "Connexion à PostgreSQL échouée"
        exit 1
    fi
    
    if ! step_create_database; then
        log_error "Création de la base de données échouée"
        exit 1
    fi
    
    if ! step_create_schema; then
        log_error "Création du schéma échouée"
        exit 1
    fi
    
    if ! step_create_indexes; then
        log_warning "Création des index échouée (non bloquant)"
    fi
    
    if ! step_verify_tables; then
        log_warning "Vérification des tables échouée"
    fi
    
    step_summary
    exit 0
}

# Lancer le script
main