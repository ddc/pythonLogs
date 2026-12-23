import functools
import threading
from collections.abc import Callable
from typing import Any, TypeVar, cast

F = TypeVar("F", bound=Callable[..., Any])
C = TypeVar("C", bound=type)


class ThreadSafeMeta(type):
    """Metaclass that automatically adds thread safety to class methods."""

    def __new__(mcs, name: str, bases: tuple, namespace: dict[str, Any], **kwargs):
        cls: Any = super().__new__(mcs, name, bases, namespace)

        if not hasattr(cls, "_lock"):
            cls._lock = threading.RLock()

        thread_safe_methods = getattr(cls, "_thread_safe_methods", None)
        if thread_safe_methods is None:
            thread_safe_methods = [
                method_name
                for method_name in namespace
                if (
                    callable(getattr(cls, method_name, None))
                    and not method_name.startswith("_")
                    and method_name not in ["__enter__", "__exit__", "__init__"]
                )
            ]

        for method_name in thread_safe_methods:
            if hasattr(cls, method_name):
                original_method = getattr(cls, method_name)
                if callable(original_method):
                    wrapped_method = thread_safe(original_method)
                    setattr(cls, method_name, wrapped_method)

        return cls


def thread_safe(func: F) -> F:
    """Decorator that automatically adds thread safety to methods."""

    @functools.wraps(func)
    def wrapper(self, *args, **kwargs):
        lock = getattr(self, "_lock", None)
        if lock is None:
            if not hasattr(self.__class__, "_lock"):
                self.__class__._lock = threading.RLock()  # noqa: SLF001
            lock = self.__class__._lock  # noqa: SLF001

        with lock:
            return func(self, *args, **kwargs)

    cast(Any, wrapper).thread_safe_wrapped = True
    return cast(F, wrapper)


def _get_wrappable_methods(cls: type) -> list:
    """Helper function to get methods that should be made thread-safe."""
    return [
        method_name
        for method_name in dir(cls)
        if (
            callable(getattr(cls, method_name, None))
            and not method_name.startswith("_")
            and method_name not in ["__enter__", "__exit__", "__init__"]
        )
    ]


def _ensure_class_has_lock(cls: Any) -> None:
    """Ensure the class has a lock attribute."""
    if not hasattr(cls, "_lock"):
        cls._lock = threading.RLock()


def _should_wrap_method(cls: type, method_name: str, original_method: Any) -> bool:
    """Check if a method should be wrapped with thread safety."""
    return (
        hasattr(cls, method_name) and callable(original_method) and not hasattr(original_method, "thread_safe_wrapped")
    )


def auto_thread_safe(thread_safe_methods: list[str] | None = None) -> Callable[[C], C]:
    """Class decorator that adds automatic thread safety to specified methods."""

    def decorator(cls: Any) -> Any:
        _ensure_class_has_lock(cls)

        if thread_safe_methods:
            cls._thread_safe_methods = thread_safe_methods

        methods_to_wrap = thread_safe_methods or _get_wrappable_methods(cls)

        for method_name in methods_to_wrap:
            original_method = getattr(cls, method_name, None)
            if callable(original_method) and _should_wrap_method(cls, method_name, original_method):
                wrapped_method = thread_safe(original_method)
                setattr(cls, method_name, wrapped_method)

        return cls

    return decorator


class AutoThreadSafe:
    """Base class that provides automatic thread safety for all public methods."""

    def __init__(self):
        if not hasattr(self, "_lock"):
            self._lock = threading.RLock()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)

        if not hasattr(cls, "_lock"):
            cls._lock = threading.RLock()

        for attr_name in dir(cls):
            if not attr_name.startswith("_"):
                attr = getattr(cls, attr_name)
                if callable(attr) and not hasattr(attr, "thread_safe_wrapped"):
                    wrapped_attr = thread_safe(attr)
                    setattr(cls, attr_name, wrapped_attr)


def synchronized_method(func: F) -> F:
    """Decorator for individual methods that need thread safety."""
    return thread_safe(func)


class ThreadSafeContext:
    """Context manager for thread-safe operations."""

    def __init__(self, lock: threading.Lock):
        self.lock = lock

    def __enter__(self):
        self.lock.acquire()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.lock.release()
