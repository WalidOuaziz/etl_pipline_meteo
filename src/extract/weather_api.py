"""
Module d'extraction des données météo via Open-Meteo API
"""

import json
import pandas as pd
import numpy as np
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any

import openmeteo_requests
import requests_cache
from retry_requests import retry

from utils.config import get_config
from utils.logger import setup_logger, log_section


class OpenMeteoExtractor:
    """
    Classe pour extraire les données météo depuis Open-Meteo API
    """
    
    def __init__(self):
        """
        Initialise l'extracteur avec la configuration et le logger
        """
        # Charger la configuration
        self.config = get_config()
        self.api_config = self.config.get_weather_api_config()
        self.cities = self.config.get_cities()
        self.paths = self.config.get_data_paths()
        
        # Setup du logger
        log_file = self.paths['logs'] / 'extract.log'
        self.logger = setup_logger('extract.weather', str(log_file))
        
        # Initialiser le client Open-Meteo
        self.client = self._setup_client()
        
        self.logger.info("OpenMeteoExtractor initialisé")
    
    def _setup_client(self) -> openmeteo_requests.Client:
        """
        Configure le client Open-Meteo avec cache et retry
        
        Returns:
            openmeteo_requests.Client: Client configuré
        """
        # Créer une session avec cache
        cache_path = str(self.paths['cache'] / 'openmeteo_cache')
        cache_expire = self.api_config['cache_expire_hours'] * 3600
        
        cache_session = requests_cache.CachedSession(
            cache_path,
            expire_after=cache_expire
        )
        
        # Ajouter retry automatique
        retry_session = retry(
            cache_session,
            retries=self.api_config['max_retries'],
            backoff_factor=self.api_config['backoff_factor']
        )
        
        # Créer et retourner le client
        client = openmeteo_requests.Client(session=retry_session)
        
        self.logger.info(f"Client Open-Meteo configuré (cache: {cache_expire}s)")
        
        return client
    
    def fetch_weather_for_city(self, city: Dict[str, Any]) -> Dict[str, Any]:
        """
        Récupère les données météo pour une ville spécifique
        
        Args:
            city: Dictionnaire avec 'name', 'latitude', 'longitude'
            
        Returns:
            dict: Données météo complètes pour la ville
            
        Raises:
            Exception: Si l'appel API échoue
        """
        self.logger.info(f"Extraction pour {city['name']}...")
        
        # Préparer les paramètres de la requête
        # Préparer les paramètres de la requête
        params = {
            "latitude": city['latitude'],
            "longitude": city['longitude'],
            "hourly": self.api_config['hourly_variables'],
            "daily": self.api_config['daily_variables'],
            "timezone": "auto",
            "past_days": 93,
        }
                                                                                                        
                
        try:
            # Appeler l'API
            responses = self.client.weather_api(
                self.api_config['base_url'],
                params=params
            )
            
            # Prendre la première réponse
            response = responses[0]
            
            # Extraire les métadonnées
            metadata = {
                'city_name': city['name'],
                'country': city['country'],
                'coordinates': {
                    'latitude': response.Latitude(),
                    'longitude': response.Longitude()
                },
                'elevation': response.Elevation(),
                'timezone': response.Timezone(),
                'timezone_offset': response.UtcOffsetSeconds()
            }
            
            # Extraire les données horaires
            hourly_data = self._extract_hourly_data(response)
            
            # Extraire les données journalières
            daily_data = self._extract_daily_data(response)
            
            result = {
                **metadata,
                'hourly': hourly_data,
                'daily': daily_data,
                'extraction_timestamp': datetime.now().isoformat()
            }
            
            self.logger.info(
                f"✓ {city['name']}: {len(hourly_data)} records horaires, "
                f"{len(daily_data)} records journaliers"
            )
            
            return result
            
        except Exception as e:
            self.logger.error(f"✗ Erreur pour {city['name']}: {str(e)}")
            raise
    
    def _extract_hourly_data(self, response) -> List[Dict[str, Any]]:
        """
        Extrait et formate les données horaires
        (Méthode simplifiée basée sur la doc Open-Meteo)
        
        Args:
            response: Réponse de l'API Open-Meteo
            
        Returns:
            list: Liste de dictionnaires avec données horaires
        """
        hourly = response.Hourly()
        
        # Créer le range de dates (exactement comme dans la doc Open-Meteo)
        hourly_data = {
            "timestamp": pd.date_range(
                start=pd.to_datetime(hourly.Time(), unit="s", utc=True),
                end=pd.to_datetime(hourly.TimeEnd(), unit="s", utc=True),
                freq=pd.Timedelta(seconds=hourly.Interval()),
                inclusive="left"
            )
        }
        
        # Extraire chaque variable
        variables = self.api_config['hourly_variables']
        for i, var_name in enumerate(variables):
            hourly_data[var_name] = hourly.Variables(i).ValuesAsNumpy()
        
        # Créer DataFrame
        df = pd.DataFrame(data=hourly_data)
        
        # Convertir timestamp en string
        df['timestamp'] = df['timestamp'].astype(str)
        
        # Convertir en liste de dicts
        records = df.to_dict('records')
        
        # Convertir les types NumPy en types Python natifs
        return self._convert_numpy_types(records)
    
    def _extract_daily_data(self, response) -> List[Dict[str, Any]]:
        """
        Extrait et formate les données journalières
        (Méthode simplifiée basée sur la doc Open-Meteo)
        
        Args:
            response: Réponse de l'API Open-Meteo
            
        Returns:
            list: Liste de dictionnaires avec données journalières
        """
        daily = response.Daily()
        
        # Créer le range de dates
        daily_data = {
            "date": pd.date_range(
                start=pd.to_datetime(daily.Time(), unit="s", utc=True),
                end=pd.to_datetime(daily.TimeEnd(), unit="s", utc=True),
                freq=pd.Timedelta(seconds=daily.Interval()),
                inclusive="left"
            )
        }
        
        # Extraire chaque variable
        variables = self.api_config['daily_variables']
        for i, var_name in enumerate(variables):
            daily_data[var_name] = daily.Variables(i).ValuesAsNumpy()
        
        # Créer DataFrame
        df = pd.DataFrame(data=daily_data)
        
        # Convertir date en string
        df['date'] = df['date'].astype(str)
        
        # Convertir en liste de dicts
        records = df.to_dict('records')
        
        # Convertir les types NumPy en types Python natifs
        return self._convert_numpy_types(records)
    
    def _convert_numpy_types(self, obj):
        """
        Convertit récursivement tous les types NumPy en types Python natifs
        pour la sérialisation JSON.
        Fonction récursive qui accepte dict, list, tuple ou valeur simple.
        """
        if isinstance(obj, dict):
            return {k: self._convert_numpy_types(v) for k, v in obj.items()}
        elif isinstance(obj, (list, tuple, np.ndarray)):
            return [self._convert_numpy_types(v) for v in obj]
        elif isinstance(obj, (np.integer,)):
            return int(obj)
        elif isinstance(obj, (np.floating, float)):
            if np.isnan(obj) or np.isinf(obj):
                return None
            return float(obj)
        elif isinstance(obj, (np.bool_, bool)):
            return bool(obj)
        elif isinstance(obj, bytes):
            return obj.decode("utf-8")
        else:
            return obj

    
    def fetch_all_cities(self) -> List[Dict[str, Any]]:
        """
        Récupère les données météo pour toutes les villes configurées
        
        Returns:
            list: Liste des données météo pour toutes les villes
        """
        log_section(self.logger, f"Extraction pour {len(self.cities)} villes")
        
        all_data = []
        success_count = 0
        error_count = 0
        
        for city in self.cities:
            try:
                data = self.fetch_weather_for_city(city)
                all_data.append(data)
                success_count += 1
            except Exception as e:
                self.logger.error(f"Impossible d'extraire {city['name']}: {str(e)}")
                error_count += 1
                continue
        
        self.logger.info(f"\nRésumé: {success_count} succès, {error_count} erreurs")
        
        return all_data
    
    def save_raw_data(self, data: List[Dict[str, Any]]) -> Path:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"weather_{timestamp}.json"
        filepath = self.paths['raw'] / filename

        output = {
            'extraction_timestamp': datetime.now().isoformat(),
            'total_cities': len(data),
            'api_provider': 'open-meteo',
            'api_url': self.api_config['base_url'],
            'cities_data': data
        }

        # Convertir toutes les valeurs en types JSON-compatibles
        output = self._convert_numpy_types(output)

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(output, f, indent=2, ensure_ascii=False)

        file_size = filepath.stat().st_size / (1024 * 1024)
        self.logger.info(f"✓ Données sauvegardées: {filename} ({file_size:.2f} MB)")

        return filepath

    
    def run(self) -> Dict[str, Any]:
        """
        Point d'entrée principal pour l'extraction
        
        Returns:
            dict: Résumé de l'extraction avec statut et informations
        """
        log_section(self.logger, "DÉBUT EXTRACTION MÉTÉO")
        
        start_time = datetime.now()
        
        try:
            # Extraire toutes les villes
            data = self.fetch_all_cities()
            
            if not data:
                self.logger.error("Aucune donnée extraite")
                return {
                    'success': False,
                    'cities_count': 0,
                    'output_file': None,
                    'duration_seconds': 0
                }
            
            # Sauvegarder les données
            output_file = self.save_raw_data(data)
            
            # Calculer la durée
            duration = (datetime.now() - start_time).total_seconds()
            
            log_section(self.logger, "EXTRACTION TERMINÉE")
            self.logger.info(f"Villes extraites: {len(data)}")
            self.logger.info(f"Fichier: {output_file.name}")
            self.logger.info(f"Durée: {duration:.2f}s")
            
            return {
                'success': True,
                'cities_count': len(data),
                'output_file': str(output_file),
                'duration_seconds': duration
            }
            
        except Exception as e:
            self.logger.exception(f"Erreur fatale: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'cities_count': 0,
                'output_file': None,
                'duration_seconds': (datetime.now() - start_time).total_seconds()
            }