from threading import RLock

from app import data_loader

_storage_lock = RLock()


def save_collection(name):
    """Persist an updated dataset collection."""
    with _storage_lock:
        data_loader.save_collection(name)


def append_action(action):
    """Persist one successful action in the JSONL log."""
    with _storage_lock:
        data_loader.append_action(action)


def reset_storage():
    """Restore original datasets and clear the action log."""
    with _storage_lock:
        return data_loader.reset_data()
