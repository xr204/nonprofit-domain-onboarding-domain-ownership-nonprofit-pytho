from domain_ownership import InfraiClient, NonprofitOnboarding, onboard_nonprofit


def test_onboarding_requires_verified_domain_and_returns_resolved_owner():
    calls = []

    def transport(request):
        calls.append((request.method, request.full_url, request.data))
        if request.full_url.endswith("/dns/domain/add"):
            return 200, {"ok": True, "data": {"zone_id": "zone-42"}}, {}
        if request.full_url.endswith("/dns/record/upsert"):
            return 200, {"ok": True, "data": {"record_id": "txt-1"}}, {}
        if request.full_url.endswith("/dns/domain/verify"):
            return 200, {"ok": True, "data": {"verified": True}}, {}
        return 200, {"ok": True, "data": {"id": "user-7", "email": "ops@harbor.org"}}, {}

    result = onboard_nonprofit(
        InfraiClient("test-key", transport=transport),
        NonprofitOnboarding("harbor.org", "infrai-domain=abc", "ops@harbor.org"),
    )

    assert result.verified is True
    assert result.zone_id == "zone-42"
    assert result.owner["id"] == "user-7"
    assert [method for method, _, _ in calls] == ["POST", "PUT", "POST", "GET"]
    assert "/dns/record/upsert" in calls[1][1]
