"""
Module de gestion des connexions à la base de données PostgreSQL
"""

import os
from contextlib import contextmanager
from typing import Optional, Dict, Any
import psycopg2
from psycopg2 import pool, sql, extras
from psycopg2.extensions import connection, cursor
import logging

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Gestionnaire de connexions à PostgreSQL avec pool de connexions"""
    
    _instance = None
    _connection_pool: Optional[pool.SimpleConnectionPool] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DatabaseManager, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._connection_pool is None:
            self._initialize_pool()
    
    @staticmethod
    def _initialize_pool():
        """Initialise le pool de connexions"""
        db_config = {
            'host': os.getenv('DB_HOST', 'localhost'),
            'port': os.getenv('DB_PORT', '5432'),
            'database': os.getenv('DB_NAME', 'meteo_db'),
            'user': os.getenv('DB_USER', 'postgres'),
            'password': os.getenv('DB_PASSWORD', 'postgres'),
        }
        
        try:
            DatabaseManager._connection_pool = pool.SimpleConnectionPool(
                minconn=int(os.getenv('DB_POOL_SIZE', 2)),
                maxconn=int(os.getenv('DB_MAX_OVERFLOW', 10)),
                **db_config
            )
            logger.info("Pool de connexions initialisé avec succès")
        except Exception as e:
            logger.error(f"Erreur lors de l'initialisation du pool: {e}")
            raise
    
    @contextmanager
    def get_connection(self) -> connection:
        """Récupère une connexion du pool"""
        conn = None
        try:
            conn = self._connection_pool.getconn()
            conn.autocommit = False
            yield conn
        except psycopg2.Error as e:
            if conn:
                conn.rollback()
            logger.error(f"Erreur de base de données: {e}")
            raise
        finally:
            if conn:
                self._connection_pool.putconn(conn)
    
    @contextmanager
    def get_cursor(self, connection: Optional[connection] = None):
        """Récupère un curseur"""
        if connection is None:
            with self.get_connection() as conn:
                with conn.cursor(cursor_factory=extras.DictCursor) as cur:
                    yield cur
                    conn.commit()
        else:
            with connection.cursor(cursor_factory=extras.DictCursor) as cur:
                yield cur
    
    def execute_query(self, query: str, params: tuple = None) -> list:
        """Exécute une requête SELECT"""
        with self.get_cursor() as cur:
            cur.execute(query, params or ())
            return cur.fetchall()
    
    def execute_update(self, query: str, params: tuple = None) -> int:
        """Exécute une requête INSERT/UPDATE/DELETE"""
        with self.get_connection() as conn:
            with self.get_cursor(conn) as cur:
                cur.execute(query, params or ())
                return cur.rowcount
    
    def executemany(self, query: str, data: list, batch_size: int = 1000) -> int:
        """Exécute plusieurs insertions par batch"""
        total_rows = 0
        
        with self.get_connection() as conn:
            conn.autocommit = True  # Autocommit pour chaque batch
            with conn.cursor(cursor_factory=extras.DictCursor) as cur:
                for i in range(0, len(data), batch_size):
                    batch = data[i:i + batch_size]
                    try:
                        extras.execute_batch(cur, query, batch, page_size=batch_size)
                        # Force un commit avec autocommit activé
                        total_rows += len(batch)
                        logger.info(f"Batch {i//batch_size + 1}: {len(batch)} lignes insérées")
                    except psycopg2.Error as e:
                        logger.error(f"Erreur lors de l'insertion du batch: {e}")
                        raise
        
        return total_rows
    
    def close_pool(self):
        """Ferme le pool de connexions"""
        if self._connection_pool:
            self._connection_pool.closeall()
            logger.info("Pool de connexions fermé")
    
    @staticmethod
    def test_connection() -> bool:
        """Teste la connexion à la base de données"""
        try:
            db = DatabaseManager()
            with db.get_connection() as conn:
                with db.get_cursor(conn) as cur:
                    cur.execute("SELECT 1")
                    logger.info("Connexion à la base de données réussie")
                    return True
        except Exception as e:
            logger.error(f"Échec de la connexion: {e}")
            return False


def initialize_schema():
    """Initialise le schéma de la base de données"""
    db = DatabaseManager()
    
    schema_path = os.path.join(
        os.path.dirname(__file__),
        '../../sql/schema.sql'
    )
    
    if not os.path.exists(schema_path):
        logger.error(f"Fichier de schéma non trouvé: {schema_path}")
        return False
    
    try:
        with open(schema_path, 'r') as f:
            schema_sql = f.read()
        
        with db.get_connection() as conn:
            with db.get_cursor(conn) as cur:
                cur.execute(schema_sql)
                logger.info("Schéma de base de données initialisé")
                return True
    except Exception as e:
        logger.error(f"Erreur lors de l'initialisation du schéma: {e}")
        return False


def create_indexes():
    """Crée les index de la base de données"""
    db = DatabaseManager()
    
    indexes_path = os.path.join(
        os.path.dirname(__file__),
        '../../sql/indexes.sql'
    )
    
    if not os.path.exists(indexes_path):
        logger.error(f"Fichier d'index non trouvé: {indexes_path}")
        return False
    
    try:
        with open(indexes_path, 'r') as f:
            indexes_sql = f.read()
        
        with db.get_connection() as conn:
            with db.get_cursor(conn) as cur:
                cur.execute(indexes_sql)
                logger.info("Index créés avec succès")
                return True
    except Exception as e:
        logger.error(f"Erreur lors de la création des index: {e}")
        return False