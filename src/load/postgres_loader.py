"""
Module de chargement des données CSV vers PostgreSQL
Adapté pour le format de données avec géolocalisation
"""

import os
import logging
from datetime import datetime
from typing import List, Dict, Any, Tuple, Optional
import pandas as pd

from src.utils.database import DatabaseManager

logger = logging.getLogger(__name__)


class PostgresLoader:
    """Charge les données CSV traitées dans PostgreSQL"""
    
    def __init__(self):
        self.db = DatabaseManager()
        self.batch_size = int(os.getenv('BATCH_SIZE', 100))
        self.extraction_timestamp = datetime.now()
        self.stats = {
            'cities_inserted': 0,
            'hourly_inserted': 0,
            'daily_inserted': 0,
            'errors': []
        }
    
    def load_all(self, data_dir: str = 'data/processed') -> bool:
        """Exécute le chargement complet"""
        logger.info("Démarrage du chargement des données")
        start_time = datetime.now()
        
        try:
            # 1. Charger et normaliser les villes depuis les CSV
            if not self._load_cities_from_csv(data_dir):
                logger.error("Erreur: Pas de villes à charger")
                return False
            
            logger.info(f"Villes chargées: {self.stats['cities_inserted']}")
            
            # 2. Charger les données horaires
            if not self._load_hourly_data(data_dir):
                logger.warning("Pas de données horaires chargées")
            
            # 3. Charger les données quotidiennes
            if not self._load_daily_data(data_dir):
                logger.warning("Pas de données quotidiennes chargées")
            
            # 4. Enregistrer le log d'extraction
            duration = (datetime.now() - start_time).total_seconds()
            self._log_extraction('SUCCESS', duration)
            
            logger.info(f"Chargement terminé avec succès en {duration:.2f}s")
            logger.info(f"Stats: {self.stats}")
            
            return True
            
        except Exception as e:
            logger.error(f"Erreur lors du chargement: {e}")
            import traceback
            traceback.print_exc()
            self._log_extraction('ERROR', 0, str(e))
            return False
    
    def _load_cities_from_csv(self, data_dir: str) -> bool:
        """Extrait et charge les villes uniques depuis les CSV"""
        logger.info("Extraction des villes depuis les CSV...")
        
        cities_data_set = {}
        
        try:
            # Trouver tous les fichiers CSV
            csv_files = []
            if os.path.exists(data_dir):
                for f in os.listdir(data_dir):
                    if f.endswith('.csv'):
                        csv_files.append(os.path.join(data_dir, f))
            
            logger.info(f"Fichiers CSV trouvés: {len(csv_files)}")
            if not csv_files:
                logger.warning("Aucun fichier CSV trouvé")
                return False
            
            # Parcourir les fichiers CSV trouvés
            for file_path in csv_files:
                logger.info(f"Traitement du fichier: {os.path.basename(file_path)}...")
                
                try:
                    df = pd.read_csv(file_path)
                    logger.info(f"  → {len(df)} lignes lues")
                except Exception as e:
                    logger.warning(f"Erreur lecture {os.path.basename(file_path)}: {e}")
                    continue
                
                # Colonnes requises pour les villes
                required_cols = ['city_name', 'latitude', 'longitude']
                
                # Vérifier les colonnes requises
                if not all(col in df.columns for col in required_cols):
                    logger.warning(f"Colonnes manquantes dans {os.path.basename(file_path)}")
                    logger.warning(f"  Colonnes disponibles: {list(df.columns)}")
                    continue
                
                # Extraire les villes uniques
                for _, row in df.iterrows():
                    try:
                        city_key = (str(row['city_name']), 
                                  float(row['latitude']), 
                                  float(row['longitude']))
                        
                        if city_key not in cities_data_set:
                            cities_data_set[city_key] = (
                                row['city_name'],
                                row.get('country'),
                                float(row['latitude']),
                                float(row['longitude']),
                                float(row['elevation']) if pd.notna(row.get('elevation')) else None,
                                row.get('timezone')
                            )
                    except Exception as e:
                        logger.debug(f"Erreur traitement ville: {e}")
                        continue
            
            logger.info(f"Villes uniques détectées: {len(cities_data_set)}")
            
            if not cities_data_set:
                logger.warning("Aucune ville trouvée dans les CSV")
                return False
            
            # Insérer les villes
            logger.info("Insertion des villes dans la BD...")
            insert_query = """
                INSERT INTO meteo.cities (city_name, country, latitude, longitude, elevation, timezone)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (city_name, latitude, longitude) DO NOTHING
            """
            
            cities_list = list(cities_data_set.values())
            logger.info(f"Début insertion de {len(cities_list)} villes...")
            rows_inserted = self.db.executemany(insert_query, cities_list, self.batch_size)
            self.stats['cities_inserted'] = len(cities_data_set)
            logger.info(f"{rows_inserted} lignes insérées ({len(cities_data_set)} uniques)")
            
            # Vérifier que les villes sont dans la BD
            logger.info("Vérification des villes dans la base de données...")
            city_check = self.db.execute_query("SELECT COUNT(*) as count FROM meteo.cities")
            if city_check and city_check[0]['count'] > 0:
                logger.info(f"✓ Villes en BD: {city_check[0]['count']}")
                
                # Afficher les villes pour debug
                cities_in_db = self.db.execute_query("SELECT city_name, latitude, longitude FROM meteo.cities")
                for city in cities_in_db:
                    logger.info(f"  • {city['city_name']} ({city['latitude']}, {city['longitude']})")
                
                return True
            else:
                logger.error("ERREUR: Aucune ville n'a été insérée!")
                return False
            
        except Exception as e:
            logger.error(f"Erreur lors de l'extraction des villes: {e}")
            import traceback
            traceback.print_exc()
            self.stats['errors'].append(('cities', str(e)))
            return False
    
    def _load_hourly_data(self, data_dir: str) -> bool:
        """Charge les données météo horaires"""
        logger.info("Chargement des données horaires...")
        
        # Trouver le fichier horaire
        hourly_file = self._find_csv_file(data_dir, 'hourly')
        if not hourly_file:
            logger.warning(f"Aucun fichier horaire trouvé dans {data_dir}")
            return True
        
        try:
            df = pd.read_csv(hourly_file, parse_dates=['timestamp'])
            logger.info(f"Lecture de {len(df)} lignes horaires")
            
            # Récupérer les IDs des villes
            city_ids = self._get_city_ids(df)
            
            # Préparer les données
            hourly_data = []
            skipped = 0
            
            for idx, row in df.iterrows():
                city_key = (str(row['city_name']).strip(), 
                           round(float(row['latitude']), 4), 
                           round(float(row['longitude']), 4))
                city_id = city_ids.get(city_key)
                
                if not city_id:
                    skipped += 1
                    if skipped <= 5:
                        logger.warning(f"Ville non trouvée: {row['city_name']} ({row['latitude']}, {row['longitude']})")
                    continue
                
                prepared_row = self._prepare_hourly_row(row, city_id)
                if prepared_row:
                    hourly_data.append(prepared_row)
            
            if skipped > 5:
                logger.warning(f"... et {skipped - 5} autres lignes avec ville non trouvée")
            
            if not hourly_data:
                logger.error("Aucune donnée horaire à insérer")
                return False
            
            # Insertion
            insert_query = self._build_hourly_insert_query()
            rows_inserted = self.db.executemany(insert_query, hourly_data, self.batch_size)
            self.stats['hourly_inserted'] = rows_inserted
            logger.info(f"{rows_inserted} enregistrements horaires chargés ({skipped} ignorés)")
            
            return True
            
        except Exception as e:
            logger.error(f"Erreur lors du chargement des données horaires: {e}")
            import traceback
            traceback.print_exc()
            self.stats['errors'].append(('hourly', str(e)))
            return False
    
    def _load_daily_data(self, data_dir: str) -> bool:
        """Charge les données météo quotidiennes"""
        logger.info("Chargement des données quotidiennes...")
        
        # Trouver le fichier quotidien
        daily_file = self._find_csv_file(data_dir, 'daily')
        if not daily_file:
            logger.warning(f"Aucun fichier quotidien trouvé dans {data_dir}")
            return True
        
        try:
            df = pd.read_csv(daily_file, parse_dates=['date'])
            logger.info(f"Lecture de {len(df)} lignes quotidiennes")
            
            # Récupérer les IDs des villes
            city_ids = self._get_city_ids(df)
            
            # Préparer les données
            daily_data = []
            skipped = 0
            
            for idx, row in df.iterrows():
                city_key = (str(row['city_name']).strip(), 
                           round(float(row['latitude']), 4), 
                           round(float(row['longitude']), 4))
                city_id = city_ids.get(city_key)
                
                if not city_id:
                    skipped += 1
                    if skipped <= 5:
                        logger.warning(f"Ville non trouvée: {row['city_name']} ({row['latitude']}, {row['longitude']})")
                    continue
                
                prepared_row = self._prepare_daily_row(row, city_id)
                if prepared_row:
                    daily_data.append(prepared_row)
            
            if skipped > 5:
                logger.warning(f"... et {skipped - 5} autres lignes avec ville non trouvée")
            
            if not daily_data:
                logger.warning("Aucune donnée quotidienne à insérer")
                return True
            
            # Insertion
            insert_query = self._build_daily_insert_query()
            rows_inserted = self.db.executemany(insert_query, daily_data, self.batch_size)
            self.stats['daily_inserted'] = rows_inserted
            logger.info(f"{rows_inserted} enregistrements quotidiens chargés ({skipped} ignorés)")
            
            return True
            
        except Exception as e:
            logger.error(f"Erreur lors du chargement des données quotidiennes: {e}")
            import traceback
            traceback.print_exc()
            self.stats['errors'].append(('daily', str(e)))
            return False
    
    @staticmethod
    def _find_csv_file(data_dir: str, file_type: str) -> Optional[str]:
        """Trouve un fichier CSV contenant 'hourly' ou 'daily'"""
        if not os.path.exists(data_dir):
            return None
        
        for f in os.listdir(data_dir):
            if f.endswith('.csv') and file_type in f.lower():
                return os.path.join(data_dir, f)
        return None
    
    def _get_city_ids(self, df: pd.DataFrame) -> Dict[Tuple, int]:
        """Récupère les IDs des villes basé sur nom + coordonnées"""
        # Récupérer tous les IDs de la BD
        query = "SELECT city_name, latitude, longitude, city_id FROM meteo.cities"
        results = self.db.execute_query(query)
        
        logger.info(f"Villes en BD: {len(results)}")
        for row in results:
            logger.info(f"  • {row['city_name']} ({row['latitude']}, {row['longitude']}) -> ID {row['city_id']}")
        
        # Créer un mapping avec matching flexible sur les coordonnées
        city_ids = {}
        for row in results:
            # Utiliser le nom de la ville comme clé principale
            city_name = str(row['city_name']).strip()
            lat = round(float(row['latitude']), 4)  # Arrondir à 4 décimales
            lon = round(float(row['longitude']), 4)
            
            key = (city_name, lat, lon)
            city_ids[key] = row['city_id']
            logger.debug(f"Ajouté clé: {key} -> {row['city_id']}")
        
        logger.info(f"IDs de villes récupérés: {len(city_ids)}")
        return city_ids
    
    @staticmethod
    def _prepare_hourly_row(row: Dict[str, Any], city_id: int) -> Optional[Tuple]:
        """Prépare une ligne de données horaires"""
        try:
            return (
                city_id,
                row.get('timestamp'),
                _safe_float(row.get('temperature_2m')),
                _safe_float(row.get('relative_humidity_2m')),
                _safe_float(row.get('dew_point_2m')),
                _safe_float(row.get('apparent_temperature')),
                _safe_float(row.get('pressure_msl')),
                _safe_float(row.get('surface_pressure')),
                _safe_float(row.get('cloud_cover')),
                _safe_float(row.get('cloud_cover_low')),
                _safe_float(row.get('cloud_cover_mid')),
                _safe_float(row.get('cloud_cover_high')),
                _safe_float(row.get('wind_speed_10m')),
                _safe_float(row.get('wind_speed_80m')),
                _safe_float(row.get('wind_speed_120m')),
                _safe_float(row.get('wind_speed_180m')),
                _safe_int(row.get('wind_direction_10m')),
                _safe_int(row.get('wind_direction_80m')),
                _safe_int(row.get('wind_direction_120m')),
                _safe_int(row.get('wind_direction_180m')),
                _safe_float(row.get('wind_gusts_10m')),
                _safe_float(row.get('shortwave_radiation')),
                _safe_float(row.get('direct_radiation')),
                _safe_float(row.get('direct_normal_irradiance')),
                _safe_float(row.get('diffuse_radiation')),
                _safe_float(row.get('global_tilted_irradiance')),
                _safe_float(row.get('vapour_pressure_deficit')),
                _safe_int(row.get('cape')),
                _safe_float(row.get('evapotranspiration')),
                _safe_float(row.get('et0_fao_evapotranspiration')),
                _safe_float(row.get('precipitation')),
                _safe_float(row.get('snowfall')),
                _safe_int(row.get('precipitation_probability')),
                _safe_float(row.get('rain')),
                _safe_float(row.get('showers')),
                _safe_int(row.get('weather_code')),
                _safe_float(row.get('snow_depth')),
                _safe_int(row.get('freezing_level_height')),
                _safe_int(row.get('visibility')),
                _safe_float(row.get('soil_temperature_0cm')),
                _safe_float(row.get('soil_temperature_6cm')),
                _safe_float(row.get('soil_temperature_18cm')),
                _safe_float(row.get('soil_temperature_54cm')),
                _safe_float(row.get('soil_moisture_0_to_1cm')),
                _safe_float(row.get('soil_moisture_1_to_3cm')),
                _safe_float(row.get('soil_moisture_3_to_9cm')),
                _safe_float(row.get('soil_moisture_9_to_27cm')),
                _safe_float(row.get('soil_moisture_27_to_81cm')),
                _safe_bool(row.get('is_day')),
                datetime.now(),
            )
        except Exception as e:
            logger.error(f"Erreur préparation row horaire: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    @staticmethod
    def _prepare_daily_row(row: Dict[str, Any], city_id: int) -> Optional[Tuple]:
        """Prépare une ligne de données quotidiennes"""
        try:
            # sunrise et sunset peuvent être 0, None, ou un timestamp
            sunrise = row.get('sunrise')
            sunset = row.get('sunset')
            
            # Convertir 0 en None
            if sunrise == 0 or pd.isna(sunrise):
                sunrise = None
            if sunset == 0 or pd.isna(sunset):
                sunset = None
            
            return (
                city_id,
                row.get('date'),
                _safe_float(row.get('temperature_2m_max')),
                _safe_float(row.get('temperature_2m_min')),
                _safe_float(row.get('precipitation_sum')),
                _safe_float(row.get('wind_speed_10m_max')),
                sunrise,
                sunset,
                _safe_int(row.get('weather_code')),
                _safe_int(row.get('precipitation_hours')),
                _safe_float(row.get('windspeed_10m_max')),
                _safe_float(row.get('windspeed_10m_min')),
                datetime.now(),
            )
        except Exception as e:
            logger.error(f"Erreur préparation row quotidienne: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    @staticmethod
    def _build_hourly_insert_query() -> str:
        """Construit la requête d'insertion des données horaires"""
        return """
            INSERT INTO meteo.weather_hourly (
                city_id, timestamp, temperature_2m, relative_humidity_2m, dew_point_2m,
                apparent_temperature, pressure_msl, surface_pressure, cloud_cover, cloud_cover_low,
                cloud_cover_mid, cloud_cover_high, wind_speed_10m, wind_speed_80m, wind_speed_120m,
                wind_speed_180m, wind_direction_10m, wind_direction_80m, wind_direction_120m,
                wind_direction_180m, wind_gusts_10m, shortwave_radiation, direct_radiation,
                direct_normal_irradiance, diffuse_radiation, global_tilted_irradiance,
                vapour_pressure_deficit, cape, evapotranspiration, et0_fao_evapotranspiration,
                precipitation, snowfall, precipitation_probability, rain, showers, weather_code,
                snow_depth, freezing_level_height, visibility, soil_temperature_0cm,
                soil_temperature_6cm, soil_temperature_18cm, soil_temperature_54cm,
                soil_moisture_0_to_1cm, soil_moisture_1_to_3cm, soil_moisture_3_to_9cm,
                soil_moisture_9_to_27cm, soil_moisture_27_to_81cm, is_day, extraction_timestamp
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
            ON CONFLICT (city_id, timestamp) DO NOTHING
        """
    
    @staticmethod
    def _build_daily_insert_query() -> str:
        """Construit la requête d'insertion des données quotidiennes"""
        return """
            INSERT INTO meteo.weather_daily (
                city_id, date, temperature_2m_max, temperature_2m_min, precipitation_sum,
                wind_speed_10m_max, sunrise, sunset, weather_code, precipitation_hours,
                windspeed_10m_max, windspeed_10m_min, extraction_timestamp
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (city_id, date) DO NOTHING
        """
    
    def _log_extraction(self, status: str, duration: float, error_msg: str = None):
        """Enregistre le log d'extraction"""
        query = """
            INSERT INTO meteo.extraction_log (
                extraction_type, start_time, end_time, rows_extracted, rows_inserted, 
                status, error_message, duration_seconds
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        total_rows = (self.stats['cities_inserted'] + 
                     self.stats['hourly_inserted'] + 
                     self.stats['daily_inserted'])
        
        try:
            self.db.execute_update(query, (
                'FULL_PIPELINE',
                self.extraction_timestamp,
                datetime.now(),
                total_rows,
                total_rows,
                status,
                error_msg,
                int(duration)
            ))
        except Exception as e:
            logger.error(f"Erreur lors de l'enregistrement du log: {e}")


def _safe_float(value: Any) -> Optional[float]:
    """Convertit une valeur en float de façon sécurisée"""
    try:
        if pd.isna(value) or value == '' or value == 'None' or value is None:
            return None
        return float(value)
    except (ValueError, TypeError):
        return None


def _safe_int(value: Any) -> Optional[int]:
    """Convertit une valeur en int de façon sécurisée"""
    try:
        if pd.isna(value) or value == '' or value == 'None' or value is None:
            return None
        return int(float(value))
    except (ValueError, TypeError):
        return None


def _safe_bool(value: Any) -> Optional[bool]:
    """Convertit une valeur en boolean de façon sécurisée"""
    try:
        if pd.isna(value) or value == '' or value == 'None' or value is None:
            return None
        if isinstance(value, bool):
            return value
        return str(value).lower() in ('true', '1', 'yes', '1.0')
    except (ValueError, TypeError):
        return None