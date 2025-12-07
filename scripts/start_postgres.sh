#!/bin/bash
echo "Démarrage de PostgreSQL..."

# Pour Ubuntu/Debian
sudo service postgresql start

# Ou si vous utilisez systemd
# sudo systemctl start postgresql

# Attendre que le service soit opérationnel
sleep 2

# Vérifier le statut
sudo service postgresql status

# Créer l'utilisateur et la base si nécessaire
sudo -u postgres psql -c "CREATE USER $DB_USER WITH PASSWORD '$DB_PASSWORD';" 2>/dev/null || true
sudo -u postgres psql -c "ALTER USER $DB_USER WITH SUPERUSER;" 2>/dev/null || true
sudo -u postgres psql -c "CREATE DATABASE $DB_NAME WITH OWNER $DB_USER;" 2>/dev/null || true

echo "PostgreSQL prêt !"