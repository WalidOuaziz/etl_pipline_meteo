-- SQL/indexes.sql
-- Création des index pour optimiser les performances

-- Index sur les tables principales
CREATE INDEX IF NOT EXISTS idx_weather_hourly_city_timestamp 
ON weather_hourly(city_id, timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_weather_hourly_timestamp 
ON weather_hourly(timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_weather_daily_city_date 
ON weather_daily(city_id, date DESC);

CREATE INDEX IF NOT EXISTS idx_weather_daily_date 
ON weather_daily(date DESC);

CREATE INDEX IF NOT EXISTS idx_cities_name_country 
ON cities(city_name, country);

-- Index sur les colonnes fréquemment filtrées
CREATE INDEX IF NOT EXISTS idx_weather_hourly_temperature 
ON weather_hourly(temperature_2m);

CREATE INDEX IF NOT EXISTS idx_weather_hourly_precipitation 
ON weather_hourly(precipitation);

CREATE INDEX IF NOT EXISTS idx_weather_hourly_wind_speed 
ON weather_hourly(wind_speed_10m);

CREATE INDEX IF NOT EXISTS idx_weather_hourly_weather_code 
ON weather_hourly(weather_code);

-- Index sur l'extraction_log pour les rapports
CREATE INDEX IF NOT EXISTS idx_extraction_log_status_time 
ON extraction_log(status, start_time DESC);

-- Index partiel pour les données récentes (optimisation)
CREATE INDEX IF NOT EXISTS idx_weather_hourly_recent 
ON weather_hourly(timestamp DESC) 
WHERE timestamp > CURRENT_DATE - INTERVAL '30 days';