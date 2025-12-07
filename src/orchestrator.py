"""
Orchestrateur du pipeline ETL complet
Gère l'extraction, la transformation et le chargement
"""

import os
import sys
from datetime import datetime
from typing import Dict, Any
import logging

from src.extract.weather_api import WeatherAPIExtractor
from src.extract.demographics import DemographicsLoader
from src.transform.cleaner import DataCleaner
from src.transform.enricher import DataEnricher
from src.transform.aggregator import DataAggregator
from src.load.postgres_loader import PostgresLoader
from src.utils.logger import setup_logging, get_logger
from src.utils.database import DatabaseManager, initialize_schema, create_indexes
from src.utils.config import Config

logger = get_logger(__name__)


class ETLOrchestrator:
    """Orchestre l'exécution complète du pipeline ETL"""
    
    def __init__(self):
        self.config = Config()
        self.db = DatabaseManager()
        self.start_time = None
        self.end_time = None
        self.stats = {
            'extraction': {},
            'transformation': {},
            'loading': {},
            'total_duration': 0,
            'status': 'PENDING'
        }
    
    def run_full_pipeline(self) -> bool:
        """Exécute le pipeline ETL complet"""
        self.start_time = datetime.now()
        logger.info("=" * 60)
        logger.info("DÉMARRAGE DU PIPELINE ETL")
        logger.info(f"Heure de démarrage: {self.start_time}")
        logger.info("=" * 60)
        
        try:
            # Étape 1: Vérifier la connexion à la BD
            logger.info("\n[1/4] Vérification de la connexion à la base de données...")
            if not self._check_database():
                raise Exception("Connexion à la base de données impossible")
            logger.info("✓ Connexion établie")
            
            # Étape 2: Extraction
            logger.info("\n[2/4] Extraction des données...")
            if not self._run_extraction():
                raise Exception("Erreur lors de l'extraction")
            logger.info("✓ Extraction complétée")
            
            # Étape 3: Transformation
            logger.info("\n[3/4] Transformation des données...")
            if not self._run_transformation():
                raise Exception("Erreur lors de la transformation")
            logger.info("✓ Transformation complétée")
            
            # Étape 4: Chargement
            logger.info("\n[4/4] Chargement des données...")
            if not self._run_loading():
                raise Exception("Erreur lors du chargement")
            logger.info("✓ Chargement complété")
            
            self._finalize_success()
            return True
            
        except Exception as e:
            logger.error(f"\n✗ ERREUR PIPELINE: {e}")
            self._finalize_error(str(e))
            return False
        
        finally:
            self.db.close_pool()
    
    def run_extraction_only(self) -> bool:
        """Exécute uniquement l'extraction"""
        self.start_time = datetime.now()
        logger.info("Lancement de l'EXTRACTION uniquement")
        
        try:
            if not self._check_database():
                raise Exception("Connexion à la base de données impossible")
            
            if not self._run_extraction():
                raise Exception("Erreur lors de l'extraction")
            
            self._finalize_success()
            return True
        except Exception as e:
            logger.error(f"Erreur lors de l'extraction: {e}")
            return False
        finally:
            self.db.close_pool()
    
    def run_transformation_only(self) -> bool:
        """Exécute uniquement la transformation"""
        self.start_time = datetime.now()
        logger.info("Lancement de la TRANSFORMATION uniquement")
        
        try:
            if not self._run_transformation():
                raise Exception("Erreur lors de la transformation")
            
            self._finalize_success()
            return True
        except Exception as e:
            logger.error(f"Erreur lors de la transformation: {e}")
            return False
    
    def run_loading_only(self) -> bool:
        """Exécute uniquement le chargement"""
        self.start_time = datetime.now()
        logger.info("Lancement du CHARGEMENT uniquement")
        
        try:
            if not self._check_database():
                raise Exception("Connexion à la base de données impossible")
            
            if not self._run_loading():
                raise Exception("Erreur lors du chargement")
            
            self._finalize_success()
            return True
        except Exception as e:
            logger.error(f"Erreur lors du chargement: {e}")
            return False
        finally:
            self.db.close_pool()
    
    def _check_database(self) -> bool:
        """Vérifie la connexion à la base de données"""
        if not DatabaseManager.test_connection():
            logger.error("Impossible de se connecter à la base de données")
            return False
        
        # Initialiser le schéma
        logger.info("Initialisation du schéma...")
        if not initialize_schema():
            logger.warning("Erreur lors de l'initialisation du schéma")
        
        # Créer les index
        logger.info("Création des index...")
        if not create_indexes():
            logger.warning("Erreur lors de la création des index")
        
        return True
    
    def _run_extraction(self) -> bool:
        """Exécute l'étape d'extraction"""
        try:
            logger.info("Extraction des données météorologiques...")
            extractor = WeatherAPIExtractor()
            
            if not extractor.extract_all():
                logger.error("Erreur lors de l'extraction des données")
                return False
            
            self.stats['extraction'] = {
                'raw_records': extractor.stats.get('raw_records', 0),
                'cities_processed': extractor.stats.get('cities_processed', 0),
                'errors': extractor.stats.get('errors', [])
            }
            
            logger.info(f"Extraction réussie: {self.stats['extraction']}")
            return True
            
        except Exception as e:
            logger.error(f"Erreur extraction: {e}")
            return False
    
    def _run_transformation(self) -> bool:
        """Exécute l'étape de transformation"""
        try:
            raw_dir = self.config.get('data.raw_dir', 'data/raw')
            processed_dir = self.config.get('data.processed_dir', 'data/processed')
            
            logger.info("Nettoyage des données...")
            cleaner = DataCleaner(raw_dir, processed_dir)
            if not cleaner.clean_all():
                logger.error("Erreur lors du nettoyage")
                return False
            
            logger.info("Enrichissement des données...")
            enricher = DataEnricher(processed_dir)
            if not enricher.enrich_all():
                logger.error("Erreur lors de l'enrichissement")
                return False
            
            logger.info("Agrégation des données...")
            aggregator = DataAggregator(processed_dir)
            if not aggregator.aggregate_all():
                logger.error("Erreur lors de l'agrégation")
                return False
            
            self.stats['transformation'] = {
                'cleaned_records': cleaner.stats.get('records_processed', 0),
                'enriched_records': enricher.stats.get('records_enriched', 0),
                'aggregated_records': aggregator.stats.get('records_aggregated', 0)
            }
            
            logger.info(f"Transformation réussie: {self.stats['transformation']}")
            return True
            
        except Exception as e:
            logger.error(f"Erreur transformation: {e}")
            return False
    
    def _run_loading(self) -> bool:
        """Exécute l'étape de chargement"""
        try:
            processed_dir = self.config.get('data.processed_dir', 'data/processed')
            
            logger.info("Chargement des données dans PostgreSQL...")
            loader = PostgresLoader()
            
            if not loader.load_all(processed_dir):
                logger.error("Erreur lors du chargement")
                return False
            
            self.stats['loading'] = {
                'cities_inserted': loader.stats['cities_inserted'],
                'hourly_inserted': loader.stats['hourly_inserted'],
                'daily_inserted': loader.stats['daily_inserted'],
                'errors': loader.stats['errors']
            }
            
            logger.info(f"Chargement réussi: {self.stats['loading']}")
            return True
            
        except Exception as e:
            logger.error(f"Erreur chargement: {e}")
            return False
    
    def _finalize_success(self):
        """Finalise l'exécution réussie"""
        self.end_time = datetime.now()
        duration = (self.end_time - self.start_time).total_seconds()
        self.stats['total_duration'] = duration
        self.stats['status'] = 'SUCCESS'
        
        logger.info("\n" + "=" * 60)
        logger.info("✓ PIPELINE ETL RÉUSSI")
        logger.info("=" * 60)
        logger.info(f"Durée totale: {duration:.2f} secondes")
        logger.info(f"Heure de fin: {self.end_time}")
        logger.info("\nStatistiques finales:")
        logger.info(f"  Extraction: {self.stats['extraction']}")
        logger.info(f"  Transformation: {self.stats['transformation']}")
        logger.info(f"  Chargement: {self.stats['loading']}")
        logger.info("=" * 60 + "\n")
    
    def _finalize_error(self, error_msg: str):
        """Finalise l'exécution avec erreur"""
        self.end_time = datetime.now()
        duration = (self.end_time - self.start_time).total_seconds()
        self.stats['total_duration'] = duration
        self.stats['status'] = 'ERROR'
        self.stats['error_message'] = error_msg
        
        logger.error("\n" + "=" * 60)
        logger.error("✗ PIPELINE ETL ÉCHOUÉ")
        logger.error("=" * 60)
        logger.error(f"Erreur: {error_msg}")
        logger.error(f"Durée: {duration:.2f} secondes")
        logger.error("=" * 60 + "\n")


if __name__ == '__main__':
    # Configuration du logging
    setup_logging()
    
    # Créer l'orchestrateur
    orchestrator = ETLOrchestrator()
    
    # Exécuter selon les arguments
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == 'extract':
            success = orchestrator.run_extraction_only()
        elif command == 'transform':
            success = orchestrator.run_transformation_only()
        elif command == 'load':
            success = orchestrator.run_loading_only()
        else:
            success = orchestrator.run_full_pipeline()
    else:
        success = orchestrator.run_full_pipeline()
    
    sys.exit(0 if success else 1)