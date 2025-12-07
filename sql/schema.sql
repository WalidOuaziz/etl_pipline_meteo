-- SQL/schema.sql
-- Script de création des tables pour la base de données météo

-- Schéma principal
CREATE SCHEMA IF NOT EXISTS meteo;
SET search_path TO meteo;

-- Table des villes (dimension)
CREATE TABLE IF NOT EXISTS cities (
    city_id SERIAL PRIMARY KEY,
    city_name VARCHAR(100) NOT NULL,
    country VARCHAR(100),
    latitude DECIMAL(9,6) NOT NULL,
    longitude DECIMAL(9,6) NOT NULL,
    elevation DECIMAL(8,2),
    timezone VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(city_name, latitude, longitude)
);

-- Table des données météo horaires (fait principal)
CREATE TABLE IF NOT EXISTS weather_hourly (
    weather_id BIGSERIAL PRIMARY KEY,
    city_id INTEGER REFERENCES cities(city_id) ON DELETE CASCADE,
    timestamp TIMESTAMP NOT NULL,
    temperature_2m DECIMAL(5,2),
    relative_humidity_2m DECIMAL(5,2),
    dew_point_2m DECIMAL(5,2),
    apparent_temperature DECIMAL(5,2),
    pressure_msl DECIMAL(7,2),
    surface_pressure DECIMAL(7,2),
    cloud_cover DECIMAL(5,2),
    cloud_cover_low DECIMAL(5,2),
    cloud_cover_mid DECIMAL(5,2),
    cloud_cover_high DECIMAL(5,2),
    wind_speed_10m DECIMAL(6,2),
    wind_speed_80m DECIMAL(6,2),
    wind_speed_120m DECIMAL(6,2),
    wind_speed_180m DECIMAL(6,2),
    wind_direction_10m INTEGER,
    wind_direction_80m INTEGER,
    wind_direction_120m INTEGER,
    wind_direction_180m INTEGER,
    wind_gusts_10m DECIMAL(6,2),
    shortwave_radiation DECIMAL(8,2),
    direct_radiation DECIMAL(8,2),
    direct_normal_irradiance DECIMAL(8,2),
    diffuse_radiation DECIMAL(8,2),
    global_tilted_irradiance DECIMAL(8,2),
    vapour_pressure_deficit DECIMAL(6,3),
    cape INTEGER,
    evapotranspiration DECIMAL(6,3),
    et0_fao_evapotranspiration DECIMAL(6,3),
    precipitation DECIMAL(6,2),
    snowfall DECIMAL(6,2),
    precipitation_probability INTEGER,
    rain DECIMAL(6,2),
    showers DECIMAL(6,2),
    weather_code INTEGER,
    snow_depth DECIMAL(5,2),
    freezing_level_height INTEGER,
    visibility INTEGER,
    soil_temperature_0cm DECIMAL(5,2),
    soil_temperature_6cm DECIMAL(5,2),
    soil_temperature_18cm DECIMAL(5,2),
    soil_temperature_54cm DECIMAL(5,2),
    soil_moisture_0_to_1cm DECIMAL(5,4),
    soil_moisture_1_to_3cm DECIMAL(5,4),
    soil_moisture_3_to_9cm DECIMAL(5,4),
    soil_moisture_9_to_27cm DECIMAL(5,4),
    soil_moisture_27_to_81cm DECIMAL(5,4),
    is_day BOOLEAN,
    extraction_timestamp TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(city_id, timestamp)
);

-- Table des données météo quotidiennes
CREATE TABLE IF NOT EXISTS weather_daily (
    daily_id BIGSERIAL PRIMARY KEY,
    city_id INTEGER REFERENCES cities(city_id) ON DELETE CASCADE,
    date DATE NOT NULL,
    temperature_2m_max DECIMAL(5,2),
    temperature_2m_min DECIMAL(5,2),
    precipitation_sum DECIMAL(6,2),
    wind_speed_10m_max DECIMAL(6,2),
    sunrise TIMESTAMP,
    sunset TIMESTAMP,
    weather_code INTEGER,
    precipitation_hours INTEGER,
    windspeed_10m_max DECIMAL(6,2),
    windspeed_10m_min DECIMAL(6,2),
    extraction_timestamp TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(city_id, date)
);

-- Table d'audit des extractions
CREATE TABLE IF NOT EXISTS extraction_log (
    log_id BIGSERIAL PRIMARY KEY,
    extraction_type VARCHAR(50) NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP,
    rows_extracted INTEGER,
    rows_inserted INTEGER,
    status VARCHAR(20) NOT NULL,
    error_message TEXT,
    duration_seconds INTEGER
);

-- Vues pour faciliter l'analyse
CREATE OR REPLACE VIEW vw_weather_summary AS
SELECT 
    c.city_name,
    c.country,
    w.timestamp::date as date,
    COUNT(*) as hourly_records,
    ROUND(AVG(w.temperature_2m), 2) as avg_temperature,
    ROUND(MIN(w.temperature_2m), 2) as min_temperature,
    ROUND(MAX(w.temperature_2m), 2) as max_temperature,
    ROUND(SUM(w.precipitation), 2) as total_precipitation,
    ROUND(AVG(w.wind_speed_10m), 2) as avg_wind_speed
FROM weather_hourly w
JOIN cities c ON w.city_id = c.city_id
GROUP BY c.city_name, c.country, w.timestamp::date
ORDER BY date DESC, city_name;

-- Vue pour les alertes météo
CREATE OR REPLACE VIEW vw_weather_alerts AS
SELECT 
    c.city_name,
    w.timestamp,
    w.temperature_2m,
    w.precipitation,
    w.wind_speed_10m,
    w.weather_code,
    CASE 
        WHEN w.temperature_2m < 0 THEN 'ALERTE_GEL'
        WHEN w.precipitation > 20 THEN 'ALERTE_PLUIE_INTENSE'
        WHEN w.wind_speed_10m > 60 THEN 'ALERTE_VENT_FORT'
        WHEN w.weather_code IN (95, 96, 99) THEN 'ALERTE_ORAGE'
        ELSE 'NORMAL'
    END as alert_type
FROM weather_hourly w
JOIN cities c ON w.city_id = c.city_id
WHERE w.temperature_2m < 0 
   OR w.precipitation > 20 
   OR w.wind_speed_10m > 60 
   OR w.weather_code IN (95, 96, 99);