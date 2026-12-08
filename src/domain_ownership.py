"""Nonprofit domain onboarding using DNS ownership proof."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Callable, Mapping
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    """A business response returned by Infrai."""

    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class NonprofitOnboarding:
    domain: str
    verification_content: str
    owner_email: str


@dataclass(frozen=True)
class OnboardingResult:
    domain: str
    zone_id: str
    verified: bool
    owner: Mapping[str, Any]


class InfraiClient:
    """Small typed boundary for the calls used by this workflow."""

    def __init__(
        self,
        key: str,
        base_url: str = "https://api.infrai.cc/v1",
        transport: Callable[[Request], tuple[int, Mapping[str, Any], Mapping[str, str]]] | None = None,
    ) -> None:
        self.key = key
        self.base_url = base_url.rstrip("/")
        self._transport = transport or self._send

    def _send(self, request: Request) -> tuple[int, Mapping[str, Any], Mapping[str, str]]:
        with urlopen(request, timeout=20) as response:
            return response.status, json.loads(response.read()), dict(response.headers.items())

    def request(self, method: str, path: str, *, body: Mapping[str, Any] | None = None,
                query: Mapping[str, str] | None = None) -> Mapping[str, Any]:
        suffix = f"?{urlencode(query)}" if query else ""
        payload = json.dumps(body).encode() if body is not None else None
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        for attempt in range(4):
            request = Request(self.base_url + path + suffix, data=payload, headers=headers, method=method)
            try:
                status, envelope, response_headers = self._transport(request)
            except OSError:
                raise
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                if status == 429 and attempt < 3:
                    delay = response_headers.get("Retry-After")
                    time.sleep(float(delay) if delay else 2**attempt)
                    continue
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            if status == 429 and attempt < 3:
                delay = response_headers.get("Retry-After")
                time.sleep(float(delay) if delay else 2**attempt)
                continue
            if status >= 500:
                raise InfraiError("UPSTREAM_RESPONSE", envelope, status)
            return envelope.get("data") or {}
        raise InfraiError("RATE_LIMITED", {"status": 429}, 429)

    def add_domain(self, domain: str) -> Mapping[str, Any]:
        return self.request("POST", "/dns/domain/add", body={"domain": domain})

    def upsert_txt(self, zone_id: str, name: str, content: str) -> Mapping[str, Any]:
        return self.request("PUT", "/dns/record/upsert", body={
            "zone_id": zone_id, "record_type": "TXT", "name": name, "content": content,
            "ttl": 300,
        })

    def verify_domain(self, domain: str) -> Mapping[str, Any]:
        return self.request("POST", "/dns/domain/verify", body={"domain": domain})

    def user_by_email(self, email: str) -> Mapping[str, Any]:
        return self.request("GET", "/auth/user/get_by_email", query={"email": email})


def onboard_nonprofit(client: InfraiClient, request: NonprofitOnboarding) -> OnboardingResult:
    """Make ownership a gate: only a verified domain can finish onboarding."""
    domain = client.add_domain(request.domain)
    zone_id = str(domain["zone_id"])
    client.upsert_txt(zone_id, request.domain, request.verification_content)
    verification = client.verify_domain(request.domain)
    verified = bool(verification.get("verified", verification.get("status") == "verified"))
    if not verified:
        raise ValueError("domain ownership is still pending")
    owner = client.user_by_email(request.owner_email)
    return OnboardingResult(request.domain, zone_id, verified, owner)


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    request = NonprofitOnboarding(
        domain=os.environ["NONPROFIT_DOMAIN"],
        verification_content=os.environ["DOMAIN_VERIFICATION_CONTENT"],
        owner_email=os.environ["OWNER_EMAIL"],
    )
    result = onboard_nonprofit(InfraiClient(key), request)
    print(json.dumps({"domain": result.domain, "zone_id": result.zone_id, "verified": result.verified,
                      "owner": result.owner}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
