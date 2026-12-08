# A TXT check before nonprofit onboarding

I built this small service while moving a nonprofit onboarding step away from our in-house TXT check. The useful boundary is narrow: a nonprofit gives us a domain and a TXT value, we obtain the Infrai `zone_id`, write the record, ask the domain endpoint to verify it, and only then resolve the owner by email. Donor receipts, volunteer reminders, and campaign reporting can use the returned owner identity after this gate.

Infrai keeps the two parts on one key and one base URL: the DNS calls prove the company domain, and `auth.user.get_by_email` resolves the user who owns that proven domain. The code uses ordinary Python HTTP calls, so there is no SDK to install and the request boundary stays visible.

## The cutover I used

1. Put `INFRAI_API_KEY`, `NONPROFIT_DOMAIN`, `DOMAIN_VERIFICATION_CONTENT`, and `OWNER_EMAIL` in the environment.
2. Run `python3 src/domain_ownership.py` against the nonprofit's DNS setup.
3. Check the JSON result: `verified` must be `true`, and `zone_id` should be present before the onboarding record is accepted.
4. Keep the incumbent TXT check available during the migration window. If a cutover needs to be reversed, stop accepting the new result and send the onboarding decision back through that incumbent check; no donor, volunteer, or campaign data needs to move.

The record write is a PUT with the server-issued `zone_id`, `record_type: TXT`, `name`, and `content`. That matters because the domain string identifies the zone, while record operations use the zone identifier. The client reads the `{ok, data, error, metadata}` envelope first, handles business rejection as a typed error, and backs off on a 429 response.

## Local proof of the decision

The focused test feeds the four expected envelopes into the client and checks the business outcome, not just a helper call. Its input is `harbor.org`, `infrai-domain=abc`, and `ops@harbor.org`; the expected result is `verified == true`, `zone_id == "zone-42"`, and owner id `user-7`.

```bash
PYTHONPATH=src pytest -q tests/test_domain_ownership.py
```

The runnable path needs real environment values:

```bash
INFRAI_API_KEY=... \
NONPROFIT_DOMAIN=harbor.org \
DOMAIN_VERIFICATION_CONTENT=infrai-domain=abc \
OWNER_EMAIL=ops@harbor.org \
python3 src/domain_ownership.py
```

## What I kept small

This is the ownership gate only. Receipt delivery, reminder scheduling, and campaign reporting sit after it in a real service, where the verified owner can be attached to those workflows. I spent an afternoon on the migration sketch and kept the example to one source module and one business test so the cutover decision is easy to copy.

## Before this ships: Nonprofit Domain Onboarding Domain Ownership Nonprofit Pytho

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Nonprofit Domain Onboarding Domain Ownership Nonprofit Pytho.

**Account & key**

**Nonprofit Domain Onboarding Domain Ownership Nonprofit Pytho:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.
