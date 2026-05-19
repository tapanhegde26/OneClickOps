"""Tasks module initialization"""
from app.tasks.celery_app import celery_app, get_celery_app

__all__ = ["celery_app", "get_celery_app"]
