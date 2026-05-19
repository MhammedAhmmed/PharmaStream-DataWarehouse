from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # Kafka
    KAFKA_BOOTSTRAP_SERVERS: str = "kafka:9092"
    KAFKA_GROUP_ID: str = "analytics-service"
    KAFKA_AUTO_OFFSET_RESET: str = "latest"

    # Redis
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str = ""

    # Sliding Window
    WINDOW_SIZE_SECONDS: int = 60
    SLIDE_INTERVAL_SECONDS: int = 5

    # API
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000

    # Top-N results
    TOP_N: int = 10

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
