-- SQL/queries.sql
-- Requêtes d'analyse utiles pour le projet météo ETL
-- Note: Toutes les tables utilisent le schéma 'meteo'

-- ============================================================
-- 1. Statistiques quotidiennes par ville
-- ============================================================
-- Affiche: température moyenne, min, max et précipitations par jour
SELECT 
    c.city_name,
    DATE(w.timestamp) as date,
    COUNT(*) as records_count,
    ROUND(AVG(w.temperature_2m), 2) as avg_temp,
    ROUND(MIN(w.temperature_2m), 2) as min_temp,
    ROUND(MAX(w.temperature_2m), 2) as max_temp,
    ROUND(SUM(w.precipitation), 2) as total_precip
FROM meteo.weather_hourly w
JOIN meteo.cities c ON w.city_id = c.city_id
WHERE w.timestamp >= CURRENT_DATE - INTERVAL '7 days'
GROUP BY c.city_name, DATE(w.timestamp)
ORDER BY date DESC, avg_temp DESC;

-- ============================================================
-- 2. Tendances de température par heure
-- ============================================================
-- Affiche: température moyenne par heure (0h-23h) sur 30 jours
WITH hourly_data AS (
    SELECT 
        DATE(timestamp) as date,
        EXTRACT(HOUR FROM timestamp) as hour,
        AVG(temperature_2m) as avg_temp
    FROM meteo.weather_hourly
    WHERE timestamp >= CURRENT_DATE - INTERVAL '30 days'
    GROUP BY DATE(timestamp), EXTRACT(HOUR FROM timestamp)
)
SELECT 
    hour,
    ROUND(AVG(avg_temp), 2) as avg_temp_by_hour,
    ROUND(MIN(avg_temp), 2) as min_temp_by_hour,
    ROUND(MAX(avg_temp), 2) as max_temp_by_hour
FROM hourly_data
GROUP BY hour
ORDER BY hour;

-- ============================================================
-- 3. Villes avec conditions météo extrêmes
-- ============================================================
-- Affiche: Alertes météo (canicule, froid, pluies, vent)
SELECT 
    c.city_name,
    c.country,
    w.timestamp,
    w.temperature_2m,
    w.precipitation,
    w.wind_speed_10m,
    w.weather_code,
    CASE 
        WHEN w.temperature_2m > 30 THEN 'CANICULE'
        WHEN w.temperature_2m < -5 THEN 'FROID_EXTREME'
        WHEN w.precipitation > 10 THEN 'FORTES_PLUIES'
        WHEN w.wind_speed_10m > 50 THEN 'VENT_VIOLENT'
        ELSE 'NORMAL'
    END as condition
FROM meteo.weather_hourly w
JOIN meteo.cities c ON w.city_id = c.city_id
WHERE w.timestamp >= CURRENT_DATE - INTERVAL '1 day'
    AND (w.temperature_2m > 30 
         OR w.temperature_2m < -5 
         OR w.precipitation > 10 
         OR w.wind_speed_10m > 50)
ORDER BY condition, temperature_2m DESC;

-- ============================================================
-- 4. Performance des extractions
-- ============================================================
-- Affiche: Durée et performance des extractions
SELECT 
    extraction_type,
    DATE(start_time) as extraction_date,
    COUNT(*) as extractions_count,
    AVG(duration_seconds) as avg_duration_seconds,
    AVG(rows_inserted) as avg_rows_inserted,
    SUM(CASE WHEN status = 'SUCCESS' THEN 1 ELSE 0 END) as success_count,
    SUM(CASE WHEN status = 'ERROR' THEN 1 ELSE 0 END) as error_count
FROM meteo.extraction_log
WHERE start_time >= CURRENT_DATE - INTERVAL '30 days'
GROUP BY extraction_type, DATE(start_time)
ORDER BY extraction_date DESC;

-- ============================================================
-- 5. Données horaires pour une ville spécifique
-- ============================================================
-- Affiche: Détail complet des données horaires (modifier le nom de la ville)
SELECT 
    w.timestamp,
    w.temperature_2m,
    w.relative_humidity_2m,
    w.precipitation,
    w.wind_speed_10m,
    w.weather_code
FROM meteo.weather_hourly w
JOIN meteo.cities c ON w.city_id = c.city_id
WHERE c.city_name = 'Alpes-Maritimes'
    AND w.timestamp >= CURRENT_DATE - INTERVAL '3 days'
ORDER BY w.timestamp DESC;

-- ============================================================
-- 6. Résumé global des données
-- ============================================================
-- Affiche: Nombre total d'enregistrements par type
SELECT 
    'Villes' as type,
    COUNT(*) as total
FROM meteo.cities
UNION ALL
SELECT 
    'Données horaires' as type,
    COUNT(*) as total
FROM meteo.weather_hourly
UNION ALL
SELECT 
    'Données quotidiennes' as type,
    COUNT(*) as total
FROM meteo.weather_daily
UNION ALL
SELECT 
    'Logs extraction' as type,
    COUNT(*) as total
FROM meteo.extraction_log;

-- ============================================================
-- 7. Température moyenne par ville (tous les temps)
-- ============================================================
-- Affiche: Comparaison des températures moyennes entre villes
SELECT 
    c.city_name,
    c.country,
    ROUND(AVG(w.temperature_2m), 2) as avg_temperature,
    ROUND(MIN(w.temperature_2m), 2) as min_temperature,
    ROUND(MAX(w.temperature_2m), 2) as max_temperature,
    ROUND(AVG(w.precipitation), 2) as avg_precipitation,
    ROUND(AVG(w.wind_speed_10m), 2) as avg_wind_speed,
    COUNT(*) as total_records
FROM meteo.weather_hourly w
JOIN meteo.cities c ON w.city_id = c.city_id
GROUP BY c.city_name, c.country
ORDER BY avg_temperature DESC;

-- ============================================================
-- 8. Plages de dates disponibles
-- ============================================================
-- Affiche: Quelles dates sont disponibles pour chaque ville
SELECT 
    c.city_name,
    MIN(w.timestamp) as first_record,
    MAX(w.timestamp) as last_record,
    COUNT(*) as total_records,
    COUNT(DISTINCT DATE(w.timestamp)) as days_covered
FROM meteo.weather_hourly w
JOIN meteo.cities c ON w.city_id = c.city_id
GROUP BY c.city_name
ORDER BY c.city_name;

-- ============================================================
-- 9. Précipitations par ville et par jour
-- ============================================================
-- Affiche: Jours avec plus de pluie
SELECT 
    c.city_name,
    DATE(w.timestamp) as date,
    ROUND(SUM(w.precipitation), 2) as total_precipitation,
    COUNT(*) as hourly_records
FROM meteo.weather_hourly w
JOIN meteo.cities c ON w.city_id = c.city_id
WHERE w.precipitation > 0
GROUP BY c.city_name, DATE(w.timestamp)
ORDER BY total_precipitation DESC
LIMIT 20;

-- ============================================================
-- 10. Humidité relative moyenne par ville
-- ============================================================
-- Affiche: Comparaison de l'humidité entre villes
SELECT 
    c.city_name,
    ROUND(AVG(w.relative_humidity_2m), 2) as avg_humidity,
    ROUND(MIN(w.relative_humidity_2m), 2) as min_humidity,
    ROUND(MAX(w.relative_humidity_2m), 2) as max_humidity
FROM meteo.weather_hourly w
JOIN meteo.cities c ON w.city_id = c.city_id
GROUP BY c.city_name
ORDER BY avg_humidity DESC;