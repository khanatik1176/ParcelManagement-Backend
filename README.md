# Parcel Management — Backend

Django REST Framework API for parcel logistics. JWT auth, domain apps, and OpenAPI docs.

## Stack

- Django 5 + Django REST Framework
- SimpleJWT (access + refresh)
- django-cors-headers
- drf-spectacular (Swagger at `/api/docs/`)
- SQLite for local development

## Project layout

```
config/           # settings, root URLs
apps/
  common/         # pagination, permissions, exceptions, health
  roles/          # Role model + /api/roles/ catalog
  users/          # custom User + auth endpoints
  parcels/        # Parcel model stub (CRUD later)
```

## Setup

```bash
# Python 3.12 recommended
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -r requirements.txt

cp .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

## Environment

| Variable | Purpose |
|----------|---------|
| `DJANGO_SECRET_KEY` | Secret key |
| `DJANGO_DEBUG` | Debug mode |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hosts |
| `CORS_ALLOWED_ORIGINS` | Frontend origins (default `http://localhost:3000`) |
| `JWT_ACCESS_MINUTES` | Access token lifetime |
| `JWT_REFRESH_DAYS` | Refresh token lifetime |

## API surface (foundation)

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET | `/api/health/` | No | Health check |
| POST | `/api/auth/login/` | No | JWT pair + user |
| POST | `/api/auth/refresh/` | No | Refresh access token |
| GET | `/api/auth/me/` | Bearer | Current user |
| GET | `/api/roles/` | No | Role catalog |
| GET | `/api/docs/` | No | Swagger UI |

### Login body

```json
{ "username": "admin", "password": "your-password" }
```

### Login response

```json
{
  "refresh": "...",
  "access": "...",
  "user": {
    "id": 1,
    "username": "admin",
    "email": "...",
    "role": {
      "id": 1,
      "code": "SUPER_ADMIN",
      "name": "SuperAdmin",
      "description": "...",
      "is_active": true
    },
    "phone": ""
  }
}
```

## Roles

Roles are stored in the `roles` app and exposed via API (not hardcoded on the client):

| Code | Name | Description |
|------|------|-------------|
| `SUPER_ADMIN` | SuperAdmin | Full system access |
| `MANAGER` | Manager | Branch admin |
| `CUSTOMER` | Customer | End customer |
| `DELIVERY_MAN` | DeliveryMan | Field delivery agent |

`GET /api/roles/` returns the catalog. Users reference a role via FK.

## Architecture notes

- Thin views; put business rules in `services.py` modules as features grow
- Apps organized by domain (`users`, `parcels`), not by technical layer
- Global DRF exception handler returns `{ success, data, error }`
