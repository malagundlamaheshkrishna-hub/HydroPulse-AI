"""
FloodGuard AI - Application Configuration
Loads environment variables, manages database connection strings,
CORS origins, and alert notification settings.
"""

import os
from pydantic_settings import BaseSettings
from typing import List

class Settings(BaseSettings):
    PROJECT_NAME: str = "HydroPulse AI"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api"
    
    # Database: Supabase PostgreSQL or local SQLite fallback
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./floodguard.db")
    
    # CORS Origins
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://*.vercel.app",
        "https://*.onrender.com",
        "*"
    ]
    
    # Alert Configuration
    CRITICAL_RISK_THRESHOLD: float = 0.75
    HIGH_RISK_THRESHOLD: float = 0.50
    MODERATE_RISK_THRESHOLD: float = 0.25
    
    # Email alert simulation / provider settings
    EMAIL_ALERTS_ENABLED: bool = False
    SMTP_SERVER: str = os.getenv("SMTP_SERVER", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", 587))
    ALERT_EMAIL_RECIPIENT: str = os.getenv("ALERT_EMAIL_RECIPIENT", "")
    
    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
