import os

from opentelemetry import trace

_tracer = None


def setup_tracing():
    global _tracer
    if _tracer:
        return _tracer
    if not (os.environ.get("FI_API_KEY") and os.environ.get("FI_SECRET_KEY")):
        _tracer = trace.get_tracer("docdrift")
        return _tracer
    from fi_instrumentation import register
    from fi_instrumentation.fi_types import ProjectType

    provider = register(
        project_type=ProjectType.OBSERVE,
        project_name="DocDrift",
        set_global_tracer_provider=True,
        verbose=False,
    )
    _tracer = provider.get_tracer("docdrift")
    return _tracer


def flush():
    provider = trace.get_tracer_provider()
    if hasattr(provider, "force_flush"):
        provider.force_flush()
