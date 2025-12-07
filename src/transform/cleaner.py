# src/transform/cleaner.py
"""
Module de nettoyage et transformation des données météo brutes
Transforme les données JSON brutes en DataFrames structurés
Gère à la fois les données horaires (hourly) et quotidiennes (daily)
"""

import pandas as pd
import json
from pathlib import Path
from typing import Optional, Tuple
import sys

# Définition des chemins des dossiers
RAW_DATA_PATH = Path("data/raw/")          # Dossier d'entrée pour les données brutes
PROCESSED_DATA_PATH = Path("data/processed/")  # Dossier de sortie pour les données nettoyées

def load_raw_json(filename: str) -> dict:
    """
    Charge le fichier JSON brut depuis data/raw/ et retourne un dictionnaire.
    
    Args:
        filename: Nom du fichier JSON à charger
    
    Returns:
        dict: Données JSON chargées sous forme de dictionnaire
    
    Raises:
        FileNotFoundError: Si le fichier n'existe pas dans le dossier raw
    """
    # Construire le chemin complet du fichier
    file_path = RAW_DATA_PATH / filename
    
    # Vérifier si le fichier existe
    if not file_path.exists():
        raise FileNotFoundError(f"Le fichier {filename} n'existe pas dans {RAW_DATA_PATH}")

    # Charger le contenu JSON
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return data


def flatten_hourly_data(data: dict) -> pd.DataFrame:
    """
    Transforme les données 'hourly' imbriquées pour toutes les villes en DataFrame.
    Extrait les données horaires de chaque ville et les combine dans un seul DataFrame.
    
    Args:
        data: Dictionnaire contenant les données JSON brutes
    
    Returns:
        pd.DataFrame: DataFrame avec toutes les données horaires combinées
    """
    all_rows = []  # Liste pour stocker toutes les lignes de données
    
    # Parcourir chaque ville dans les données
    for city in data.get("cities_data", []):
        # Extraire les informations de la ville
        city_name = city.get("city_name")
        country = city.get("country")
        latitude = city.get("coordinates", {}).get("latitude")
        longitude = city.get("coordinates", {}).get("longitude")
        elevation = city.get("elevation")
        timezone = city.get("timezone")
        
        # Vérifier si des données horaires existent pour cette ville
        hourly_list = city.get("hourly", [])
        if not hourly_list:
            print(f"[WARNING] Aucune donnée horaire pour {city_name}")
            continue
        
        # Parcourir chaque enregistrement horaire de la ville
        for hourly in hourly_list:
            # Copier les données horaires et ajouter les métadonnées de la ville
            row = hourly.copy()
            row.update({
                "city_name": city_name,
                "country": country,
                "latitude": latitude,
                "longitude": longitude,
                "elevation": elevation,
                "timezone": timezone
            })
            all_rows.append(row)  # Ajouter la ligne complète à la liste
    
    # Vérifier si des données ont été trouvées
    if not all_rows:
        raise ValueError("Aucune donnée horaire trouvée dans le fichier")
    
    # Convertir la liste de dictionnaires en DataFrame pandas
    df = pd.DataFrame(all_rows)
    return df


def flatten_daily_data(data: dict) -> pd.DataFrame:
    """
    Transforme les données 'daily' imbriquées pour toutes les villes en DataFrame.
    Extrait les données quotidiennes de chaque ville et les combine dans un seul DataFrame.
    
    Args:
        data: Dictionnaire contenant les données JSON brutes
    
    Returns:
        pd.DataFrame: DataFrame avec toutes les données quotidiennes combinées
    """
    all_rows = []  # Liste pour stocker toutes les lignes de données
    
    # Parcourir chaque ville dans les données
    for city in data.get("cities_data", []):
        # Extraire les informations de la ville
        city_name = city.get("city_name")
        country = city.get("country")
        latitude = city.get("coordinates", {}).get("latitude")
        longitude = city.get("coordinates", {}).get("longitude")
        elevation = city.get("elevation")
        timezone = city.get("timezone")
        
        # Vérifier si des données quotidiennes existent pour cette ville
        daily_list = city.get("daily", [])
        if not daily_list:
            print(f"[WARNING] Aucune donnée quotidienne pour {city_name}")
            continue
        
        # Parcourir chaque enregistrement quotidien de la ville
        for daily in daily_list:
            # Copier les données quotidiennes et ajouter les métadonnées de la ville
            row = daily.copy()
            row.update({
                "city_name": city_name,
                "country": country,
                "latitude": latitude,
                "longitude": longitude,
                "elevation": elevation,
                "timezone": timezone
            })
            all_rows.append(row)  # Ajouter la ligne complète à la liste
    
    # Vérifier si des données ont été trouvées
    if not all_rows:
        raise ValueError("Aucune donnée quotidienne trouvée dans le fichier")
    
    # Convertir la liste de dictionnaires en DataFrame pandas
    df = pd.DataFrame(all_rows)
    return df


def clean_weather_data(df: pd.DataFrame, data_type: str = "hourly") -> pd.DataFrame:
    """
    Nettoie les données météo : timestamps, valeurs manquantes et normalisation des colonnes.
    
    Args:
        df: DataFrame brut à nettoyer
        data_type: Type de données ('hourly' pour horaires, 'daily' pour quotidiennes)
    
    Returns:
        pd.DataFrame: DataFrame nettoyé et structuré
    """
    # 1. Normalisation des noms de colonnes
    # Convertir en minuscules et remplacer les espaces par des underscores
    df.columns = [str(col).lower().replace(" ", "_").replace("-", "_") for col in df.columns]
    
    # 2. Nettoyage des timestamps selon le type de données
    if data_type == "hourly" and "timestamp" in df.columns:
        # Convertir la colonne timestamp en format datetime pandas pour les données horaires
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors='coerce')
    elif data_type == "daily" and "date" in df.columns:
        # Convertir la colonne date en format datetime pandas pour les données quotidiennes
        df["date"] = pd.to_datetime(df["date"], errors='coerce')
    
    # 3. Gestion des valeurs manquantes
    for col in df.columns:
        if df[col].isnull().any():  # Vérifier si la colonne contient des valeurs manquantes
            if pd.api.types.is_numeric_dtype(df[col]):
                # Pour les colonnes numériques : remplacer par la médiane (plus robuste que la moyenne)
                median_val = df[col].median()
                df[col].fillna(median_val, inplace=True)
                print(f"[INFO] Colonne '{col}': {df[col].isnull().sum()} valeurs manquantes remplacées par médiane ({median_val:.2f})")
            elif pd.api.types.is_string_dtype(df[col]):
                # Pour les colonnes texte
                df[col].fillna("unknown", inplace=True)
                print(f"[INFO] Colonne '{col}': {df[col].isnull().sum()} valeurs manquantes remplacées par 'unknown'")
            elif pd.api.types.is_datetime64_any_dtype(df[col]):
                # Pour les dates/times, remplacer par la valeur précédente
                df[col].fillna(method='ffill', inplace=True)
                print(f"[INFO] Colonne '{col}': {df[col].isnull().sum()} valeurs manquantes remplacées par forward fill")
    
    # 4. Supprimer les doublons éventuels
    if data_type == "hourly" and "timestamp" in df.columns:
        initial_count = len(df)
        df = df.drop_duplicates(subset=["city_name", "timestamp"])
        removed_duplicates = initial_count - len(df)
        if removed_duplicates > 0:
            print(f"[INFO] {removed_duplicates} doublons supprimés (critère: city_name + timestamp)")
    
    elif data_type == "daily" and "date" in df.columns:
        initial_count = len(df)
        df = df.drop_duplicates(subset=["city_name", "date"])
        removed_duplicates = initial_count - len(df)
        if removed_duplicates > 0:
            print(f"[INFO] {removed_duplicates} doublons supprimés (critère: city_name + date)")
    
    # 5. Trier les données par ville et date
    if data_type == "hourly" and "timestamp" in df.columns:
        df = df.sort_values(["city_name", "timestamp"])
        print(f"[INFO] Données triées par city_name et timestamp")
    elif data_type == "daily" and "date" in df.columns:
        df = df.sort_values(["city_name", "date"])
        print(f"[INFO] Données triées par city_name et date")
    
    # 6. Réinitialiser l'index pour avoir un index propre
    df = df.reset_index(drop=True)
    
    return df


def save_processed_data(df: pd.DataFrame, filename: str, data_type: str) -> None:
    """
    Sauvegarde le DataFrame nettoyé en CSV dans data/processed/.
    
    Args:
        df: DataFrame nettoyé à sauvegarder
        filename: Nom du fichier de sortie
        data_type: Type de données ('hourly' ou 'daily')
    """
    # Créer le dossier processed s'il n'existe pas
    PROCESSED_DATA_PATH.mkdir(parents=True, exist_ok=True)
    
    # Construire le chemin complet du fichier de sortie
    out_file = PROCESSED_DATA_PATH / filename
    
    # Sauvegarde du DataFrame en CSV sans index
    df.to_csv(out_file, index=False, encoding='utf-8')
    
    # Afficher des informations sur le fichier sauvegardé
    file_size_kb = out_file.stat().st_size / 1024
    print(f"[SUCCESS] Données {data_type} sauvegardées dans: {filename}")
    print(f"          • Taille: {file_size_kb:.1f} KB")
    print(f"          • Lignes: {len(df):,}")
    print(f"          • Colonnes: {len(df.columns)}")
    
    # Afficher les 5 premières colonnes comme exemple
    print(f"          • Colonnes principales: {', '.join(df.columns[:5])}...")


def get_data_statistics(df: pd.DataFrame, data_type: str) -> dict:
    """
    Génère des statistiques descriptives sur les données.
    
    Args:
        df: DataFrame à analyser
        data_type: Type de données ('hourly' ou 'daily')
    
    Returns:
        dict: Statistiques descriptives
    """
    stats = {
        "type": data_type,
        "total_rows": len(df),
        "total_columns": len(df.columns),
        "cities": df["city_name"].nunique() if "city_name" in df.columns else 0,
        "date_range": {},
        "numeric_columns": [],
        "categorical_columns": [],
        "missing_values": {}
    }
    
    # Plage de dates
    if data_type == "hourly" and "timestamp" in df.columns:
        stats["date_range"]["start"] = df["timestamp"].min()
        stats["date_range"]["end"] = df["timestamp"].max()
        stats["date_range"]["days"] = (df["timestamp"].max() - df["timestamp"].min()).days
    elif data_type == "daily" and "date" in df.columns:
        stats["date_range"]["start"] = df["date"].min()
        stats["date_range"]["end"] = df["date"].max()
        stats["date_range"]["days"] = (df["date"].max() - df["date"].min()).days
    
    # Classification des colonnes et valeurs manquantes
    for col in df.columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            stats["numeric_columns"].append(col)
        elif pd.api.types.is_string_dtype(df[col]) or pd.api.types.is_categorical_dtype(df[col]):
            stats["categorical_columns"].append(col)
        
        missing_count = df[col].isnull().sum()
        if missing_count > 0:
            stats["missing_values"][col] = {
                "count": missing_count,
                "percentage": (missing_count / len(df)) * 100
            }
    
    return stats


# Point d'entrée principal du script
if __name__ == "__main__":
    try:
        print("\n" + "="*60)
        print("    NETTOYAGE ET TRANSFORMATION DES DONNÉES MÉTÉO")
        print("="*60 + "\n")
        
        # 1. Récupération du nom du fichier JSON en argument de ligne de commande
        #    Utilise le premier argument si fourni, sinon utilise le fichier le plus récent
        if len(sys.argv) > 1:
            json_file = sys.argv[1]
            print(f"[INFO] Utilisation du fichier spécifié: {json_file}")
        else:
            # Chercher le fichier JSON le plus récent dans le dossier raw
            json_files = list(RAW_DATA_PATH.glob("weather_*.json"))
            if not json_files:
                raise FileNotFoundError(f"Aucun fichier weather_*.json trouvé dans {RAW_DATA_PATH}")
            
            json_file = max(json_files, key=lambda x: x.stat().st_mtime).name
            print(f"[INFO] Utilisation du fichier le plus récent: {json_file}")
        
        # 2. Chargement des données brutes depuis le fichier JSON
        print(f"\n[ÉTAPE 1] Chargement des données depuis: {json_file}")
        raw_data = load_raw_json(json_file)
        
        # Extraire le timestamp d'extraction pour l'ajouter aux données
        extraction_timestamp = raw_data.get("extraction_timestamp", "")
        
        # Vérifier s'il y a des données de villes
        cities_data = raw_data.get("cities_data", [])
        if not cities_data:
            raise ValueError("Aucune donnée de ville trouvée dans le fichier JSON")
        
        print(f"[INFO] Fichier contient {len(cities_data)} villes")
        
        # 3. TRAITEMENT DES DONNÉES HORAIRES
        print(f"\n[ÉTAPE 2] Traitement des données horaires...")
        try:
            # Transformation des données horaires imbriquées en DataFrame plat
            df_hourly = flatten_hourly_data(raw_data)
            print(f"[INFO] {len(df_hourly)} enregistrements horaires trouvés")
            
            # Nettoyage des données horaires
            df_hourly_clean = clean_weather_data(df_hourly, data_type="hourly")
            
            # Ajouter le timestamp d'extraction
            df_hourly_clean["extraction_timestamp"] = extraction_timestamp
            
            # Générer des statistiques
            hourly_stats = get_data_statistics(df_hourly_clean, "hourly")
            
            # Sauvegarde des données horaires nettoyées
            base_name = Path(json_file).stem
            hourly_filename = f"{base_name}_hourly_cleaned.csv"
            save_processed_data(df_hourly_clean, hourly_filename, data_type="hourly")
            
            print(f"[STATS] Données horaires:")
            print(f"        • Villes: {hourly_stats['cities']}")
            print(f"        • Période: {hourly_stats['date_range'].get('start', 'N/A')} à {hourly_stats['date_range'].get('end', 'N/A')}")
            print(f"        • Colonnes numériques: {len(hourly_stats['numeric_columns'])}")
            
        except ValueError as e:
            print(f"[WARNING] Impossible de traiter les données horaires: {e}")
            df_hourly_clean = None
        
        # 4. TRAITEMENT DES DONNÉES QUOTIDIENNES
        print(f"\n[ÉTAPE 3] Traitement des données quotidiennes...")
        try:
            # Transformation des données quotidiennes imbriquées en DataFrame plat
            df_daily = flatten_daily_data(raw_data)
            print(f"[INFO] {len(df_daily)} enregistrements quotidiens trouvés")
            
            # Nettoyage des données quotidiennes
            df_daily_clean = clean_weather_data(df_daily, data_type="daily")
            
            # Ajouter le timestamp d'extraction
            df_daily_clean["extraction_timestamp"] = extraction_timestamp
            
            # Générer des statistiques
            daily_stats = get_data_statistics(df_daily_clean, "daily")
            
            # Sauvegarde des données quotidiennes nettoyées
            base_name = Path(json_file).stem
            daily_filename = f"{base_name}_daily_cleaned.csv"
            save_processed_data(df_daily_clean, daily_filename, data_type="daily")
            
            print(f"[STATS] Données quotidiennes:")
            print(f"        • Villes: {daily_stats['cities']}")
            print(f"        • Période: {daily_stats['date_range'].get('start', 'N/A')} à {daily_stats['date_range'].get('end', 'N/A')}")
            print(f"        • Colonnes numériques: {len(daily_stats['numeric_columns'])}")
            
        except ValueError as e:
            print(f"[WARNING] Impossible de traiter les données quotidiennes: {e}")
            df_daily_clean = None
        
        # 5. RÉSUMÉ FINAL
        print(f"\n" + "="*60)
        print("    RÉSUMÉ DU TRAITEMENT")
        print("="*60)
        
        summary = {
            "Fichier source": json_file,
            "Timestamp extraction": extraction_timestamp,
            "Nombre de villes": len(cities_data)
        }
        
        if df_hourly_clean is not None:
            summary["Données horaires"] = {
                "Fichier": f"{Path(json_file).stem}_hourly_cleaned.csv",
                "Enregistrements": len(df_hourly_clean),
                "Colonnes": len(df_hourly_clean.columns)
            }
        
        if df_daily_clean is not None:
            summary["Données quotidiennes"] = {
                "Fichier": f"{Path(json_file).stem}_daily_cleaned.csv",
                "Enregistrements": len(df_daily_clean),
                "Colonnes": len(df_daily_clean.columns)
            }
        
        # Afficher le résumé
        for key, value in summary.items():
            if isinstance(value, dict):
                print(f"\n{key}:")
                for subkey, subvalue in value.items():
                    print(f"  • {subkey}: {subvalue}")
            else:
                print(f"• {key}: {value}")
        
        print(f"\n[SUCCESS] Transformation terminée avec succès!")
        print("="*60 + "\n")
        
    except FileNotFoundError as e:
        print(f"\n[ERROR] {e}")
        print("Veuillez spécifier un fichier valide ou exécuter d'abord l'extraction.")
        sys.exit(1)
    except ValueError as e:
        print(f"\n[ERROR] Erreur dans les données: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Erreur inattendue: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)