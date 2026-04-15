# Fallback service с Prometheus

## Какво има в проекта
- Python `Flask` услуга с endpoint-и:
  - `GET /todos` - чете от primary backend и при проблем ползва fallback backend
  - `GET /metrics` - Prometheus метрики
- Counter метрика: `fallback_triggered_total`
- JSON логове при всяко fallback събитие
- Docker Compose със:
  - `app` (fallback service)
  - `prometheus` (scrape на `app:8000/metrics`)

## Стартиране
```bash
docker compose up --build
```

Приложението е на:
- http://localhost:8000/todos
- http://localhost:8000/metrics

Prometheus е на:
- http://localhost:9090

## Как да задействаш fallback ръчно (за демо)
Извикай:
```bash
curl "http://localhost:8000/todos?force_fallback=1"
```

Това увеличава `fallback_triggered_total` с 1 и записва JSON лог.

## Проверка в Prometheus UI
1. Отвори `http://localhost:9090`
2. В полето `Expression` въведи:
   - `fallback_triggered_total`
3. Натисни `Execute`
4. Смени таба на `Graph`
5. Направи screenshot на графиката/стойността

## Примерен JSON лог при fallback
```json
{
  "timestamp": "2026-04-15T08:00:00.000000+00:00",
  "level": "WARNING",
  "message": "Fallback activated",
  "logger": "fallback-service",
  "event": "fallback_triggered",
  "primary_url": "https://jsonplaceholder.typicode.com/todos",
  "fallback_url": "https://dummyjson.com/todos",
  "error": "..."
}
```
