"""
Module de gestion du système de logging
"""

import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler
from datetime import datetime


# Couleurs pour la console
class LogColors:
    """Codes couleurs ANSI pour les logs console"""
    RESET = '\033[0m'
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    BOLD = '\033[1m'


class ColoredFormatter(logging.Formatter):
    """
    Formatter personnalisé avec couleurs pour la console
    """
    
    COLORS = {
        'DEBUG': LogColors.CYAN,
        'INFO': LogColors.GREEN,
        'WARNING': LogColors.YELLOW,
        'ERROR': LogColors.RED,
        'CRITICAL': LogColors.RED + LogColors.BOLD
    }
    
    def format(self, record):
        """
        Formate le message de log avec couleurs
        
        Args:
            record: Enregistrement de log
            
        Returns:
            str: Message formaté avec couleurs
        """
        # Obtenir la couleur selon le niveau
        color = self.COLORS.get(record.levelname, LogColors.RESET)
        
        # Formater le message
        record.levelname = f"{color}{record.levelname}{LogColors.RESET}"
        
        return super().format(record)


def setup_logger(name: str, log_file: str = None, level: str = 'INFO') -> logging.Logger:
    """
    Configure et retourne un logger
    
    Args:
        name: Nom du logger (ex: 'extract.weather')
        log_file: Chemin du fichier de log (optionnel)
        level: Niveau de log (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        
    Returns:
        logging.Logger: Logger configuré
    """
    # Créer le logger
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))
    
    # Éviter la duplication si le logger existe déjà
    if logger.handlers:
        return logger
    
    # Format des logs
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    date_format = '%Y-%m-%d %H:%M:%S'
    
    # Handler pour la console (avec couleurs)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)
    console_formatter = ColoredFormatter(log_format, datefmt=date_format)
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    # Handler pour le fichier (si spécifié)
    if log_file:
        # Créer le dossier si nécessaire
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Handler rotatif (10 MB max, 5 backups)
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)
        file_formatter = logging.Formatter(log_format, datefmt=date_format)
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
    
    return logger


def log_separator(logger: logging.Logger, char: str = '=', length: int = 60):
    """
    Log une ligne de séparation
    
    Args:
        logger: Logger à utiliser
        char: Caractère de séparation
        length: Longueur de la ligne
    """
    logger.info(char * length)


def log_section(logger: logging.Logger, title: str):
    """
    Log un titre de section
    
    Args:
        logger: Logger à utiliser
        title: Titre de la section
    """
    log_separator(logger)
    logger.info(f" {title}")
    log_separator(logger)


def log_dict(logger: logging.Logger, data: dict, title: str = None):
    """
    Log un dictionnaire de manière formatée
    
    Args:
        logger: Logger à utiliser
        data: Dictionnaire à logger
        title: Titre optionnel
    """
    if title:
        logger.info(title)
    
    for key, value in data.items():
        logger.info(f"  {key}: {value}")