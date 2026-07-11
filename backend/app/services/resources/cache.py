import functools
import json
import time


def ttl_cache(ttl_seconds: int = 86400, maxsize: int = 256):
    """Cache TTL en mémoire pour coroutines — protège les quotas des API externes.

    Perdu au redémarrage : acceptable pour un usage mono-utilisateur.
    Seuls les résultats réussis sont mis en cache (les exceptions ne le sont pas).
    """

    def decorator(func):
        store: dict = {}

        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            key = json.dumps([args, kwargs], default=str, sort_keys=True)
            now = time.monotonic()
            hit = store.get(key)
            if hit is not None and now - hit[0] < ttl_seconds:
                return hit[1]
            value = await func(*args, **kwargs)
            if len(store) >= maxsize:
                oldest = min(store, key=lambda k: store[k][0])
                store.pop(oldest, None)
            store[key] = (now, value)
            return value

        wrapper.cache_clear = store.clear
        return wrapper

    return decorator
