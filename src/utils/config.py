"""
Module de gestion de la configuration centralisée
"""

import os
import json
import yaml
from pathlib import Path
from dotenv import load_dotenv
from typing import Dict, List, Any


class Config:
    """
    Classe de gestion de la configuration du projet
    """
    
    def __init__(self):
        """
        Initialise la configuration en chargeant tous les fichiers nécessaires
        """
        # Définir le chemin racine du projet
        self.project_root = Path(__file__).parent.parent.parent
        
        # Charger les variables d'environnement
        env_path = self.project_root / '.env'
        load_dotenv(env_path)
        
        # Charger le fichier YAML
        config_yaml_path = self.project_root / 'config' / 'config.yaml'
        with open(config_yaml_path, 'r', encoding='utf-8') as f:
            self.yaml_config = yaml.safe_load(f)
        
        # Charger la liste des villes
        cities_json_path = self.project_root / 'config' / 'cities.json'
        with open(cities_json_path, 'r', encoding='utf-8') as f:
            self.cities_data = json.load(f)
    
    def get_weather_api_config(self) -> Dict[str, Any]:
        """
        Retourne la configuration de l'API météo Open-Meteo
        
        Returns:
            dict: Configuration API avec URL, variables, paramètres
        """
        return {
            'base_url': os.getenv('WEATHER_API_URL', 'https://api.open-meteo.com/v1/forecast'),
            'cache_expire_hours': int(os.getenv('CACHE_EXPIRE_HOURS', 1)),
            'max_retries': int(os.getenv('MAX_RETRIES', 5)),
            'backoff_factor': float(os.getenv('BACKOFF_FACTOR', 0.2)),
            'timeout': int(os.getenv('TIMEOUT_SECONDS', 30)),
            'hourly_variables': self.yaml_config['weather_api']['hourly_variables'],
            'daily_variables': self.yaml_config['weather_api']['daily_variables'],
            'forecast_days': self.yaml_config['data']['forecast_days']
        }
    
    def get_cities(self) -> List[Dict[str, Any]]:
        """
        Retourne la liste des villes à monitorer
        
        Returns:
            list: Liste de dictionnaires avec nom, pays, latitude, longitude
        """
        return self.cities_data['cities']
    
    def get_data_paths(self) -> Dict[str, Path]:
        """
        Retourne les chemins des dossiers de données
        
        Returns:
            dict: Chemins pour raw, processed, logs, cache
        """
        return {
            'raw': self.project_root / 'data' / 'raw',
            'processed': self.project_root / 'data' / 'processed',
            'logs': self.project_root / 'logs',
            'cache': self.project_root / '.cache'
        }
    
    def get_logging_config(self) -> Dict[str, Any]:
        """
        Retourne la configuration du système de logging
        
        Returns:
            dict: Configuration des logs
        """
        return {
            'level': self.yaml_config['logging']['level'],
            'format': self.yaml_config['logging']['format'],
            'file_max_bytes': self.yaml_config['logging']['file_max_bytes'],
            'backup_count': self.yaml_config['logging']['backup_count']
        }
    
    def validate(self) -> bool:
        """
        Valide que toutes les configurations nécessaires sont présentes
        
        Returns:
            bool: True si tout est OK, False sinon
            
        Raises:
            ValueError: Si des configurations essentielles sont manquantes
        """
        # Vérifier les variables d'environnement essentielles
        required_env = ['WEATHER_API_URL']
        missing_env = [var for var in required_env if not os.getenv(var)]
        
        if missing_env:
            raise ValueError(f"Variables d'environnement manquantes: {missing_env}")
        
        # Vérifier que des villes sont définies
        if not self.cities_data['cities']:
            raise ValueError("Aucune ville définie dans cities.json")
        
        # Vérifier que les chemins existent
        paths = self.get_data_paths()
        for path_name, path_value in paths.items():
            if not path_value.exists():
                path_value.mkdir(parents=True, exist_ok=True)
        
        return True


# Instance singleton pour réutilisation
_config_instance = None

def get_config() -> Config:
    """
    Retourne l'instance singleton de Config
    
    Returns:
        Config: Instance de configuration
    """
    global _config_instance
    if _config_instance is None:
        _config_instance = Config()
        _config_instance.validate()
    return _config_instance