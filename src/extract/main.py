#!/usr/bin/env python3
"""
Point d'entrée principal pour l'extraction des données météo
"""

import sys
from weather_api import OpenMeteoExtractor
from utils.logger import setup_logger, log_section


def main():
    """
    Exécute l'extraction complète des données météo
    
    Returns:
        int: Code de sortie (0 = succès, 1 = erreur)
    """
    # Setup du logger principal
    logger = setup_logger('extract.main', 'logs/extract.log')
    
    try:
        log_section(logger, "PROCESSUS D'EXTRACTION")
        
        # Créer l'extracteur
        extractor = OpenMeteoExtractor()
        
        # Lancer l'extraction
        result = extractor.run()
        
        # Vérifier le résultat
        if result['success']:
            logger.info("\n✓ Extraction réussie!")
            return 0
        else:
            logger.error("\n✗ Échec de l'extraction")
            if 'error' in result:
                logger.error(f"Erreur: {result['error']}")
            return 1
            
    except KeyboardInterrupt:
        logger.warning("\n⚠ Extraction interrompue par l'utilisateur")
        return 130
        
    except Exception as e:
        logger.exception(f"\n✗ Erreur fatale: {str(e)}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)