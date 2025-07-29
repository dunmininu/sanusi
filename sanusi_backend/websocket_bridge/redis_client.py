import redis
import os
from django.conf import settings

redis_client = redis.Redis(
    host=os.environ.get("REDIS_HOST", "redis"),  # Use 'redis' not 'localhost'
    port=int(os.environ.get("REDIS_PORT", 6379)),
    db=0,
    decode_responses=True
)
