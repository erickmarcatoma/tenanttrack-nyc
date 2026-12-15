# Migrations

Alembic migrations for the alerts tables. `DATABASE_URL` must be set.

```bash
alembic upgrade head                                   # apply all migrations
alembic revision --autogenerate -m "describe change"   # after editing app/db/models.py
```

The daily alerts workflow runs `alembic upgrade head` before the job, so new
migrations reach production on the next run (or a manual run).
