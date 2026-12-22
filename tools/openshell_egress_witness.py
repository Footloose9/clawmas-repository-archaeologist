#!/usr/bin/env python3
"""Read-only, metadata-only OpenShell egress witness.

Run inside the intended NVIDIA OpenShell sandbox. Do not infer permission
enforcement solely from a status code without the host-side comparison.
"""
import argparse
import json
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

DEFAULT_BASE = "http://192.168.65.254:11434"


class _RejectRedirects(HTTPRedirectHandler):
    """Refuse every redirect so a 3xx can never be scored as the expected 200/403."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def default_opener():
    # ProxyHandler({}) bypasses ambient proxies; _RejectRedirects fails any 3xx.
    return build_opener(ProxyHandler({}), _RejectRedirects())


def probe(opener, base, path):
    request = Request(base.rstrip("/") + path, method="GET",
                      headers={"Accept": "application/json"})
    try:
        with opener.open(request, timeout=8) as response:
            return {"path": path, "http_status": response.status,
                    "body_discarded": True}
    except HTTPError as error:
        try:
            code = error.code
        finally:
            error.close()
        return {"path": path, "http_status": code,
                "body_discarded": True}
    except (URLError, TimeoutError, OSError) as error:
        return {"path": path, "http_status": None,
                "error_type": type(error).__name__}


def run(base=DEFAULT_BASE, *, opener=None):
    opener = opener if opener is not None else default_opener()
    approved = probe(opener, base, "/v1/models")
    disallowed = probe(opener, base, "/api/tags")
    return {"schema": "clawmas.openshell.metadata-egress-witness.v1",
            "allowed": approved, "denied": disallowed,
            "expected_allow": approved["http_status"] == 200,
            "expected_deny": disallowed["http_status"] == 403,
            "requests": "GET metadata only; no inference requests",
            "authority_effect": "NONE"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=DEFAULT_BASE)
    args = parser.parse_args()
    result = run(args.base)
    print(json.dumps(result, sort_keys=True))
    if not (result["expected_allow"] and result["expected_deny"]):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
