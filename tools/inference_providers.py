"""Provider selection independent of credentials and transport implementation."""
import os
from dataclasses import dataclass
from urllib.parse import urlsplit

@dataclass(frozen=True)
class Provider:
    name: str
    transport: str
    endpoint: str
    credential_env: str
    model: str

def resolve(config, transports, environ=None):
    environ = os.environ if environ is None else environ
    provider = Provider(**config)
    if provider.transport not in transports:
        raise ValueError("unsupported transport")
    url = urlsplit(provider.endpoint)
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError("expected HTTPS provider endpoint without embedded credentials")
    if not provider.name or not provider.model or not provider.credential_env:
        raise ValueError("incomplete provider configuration")
    credential = environ.get(provider.credential_env)
    if not credential:
        raise ValueError("provider credential unavailable: " + provider.credential_env)
    return provider, transports[provider.transport], credential

def invoke(config, transports, packet, environ=None):
    provider, transport, credential = resolve(config, transports, environ)
    result = transport(provider, credential, packet)
    return {"provider": provider.name, "transport": provider.transport,
            "requested_model": provider.model, "result": result}
