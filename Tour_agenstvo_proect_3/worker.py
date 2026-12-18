import os
import redis

r = redis.Redis.from_url(os.environ.get("REDIS_URL", "redis://redis:6379/0"), decode_responses=True)
pubsub = r.pubsub()
pubsub.subscribe("booking_events")

for msg in pubsub.listen():
    if msg["type"] == "message":
        print(f"EVENT: {msg['data']}", flush=True)
