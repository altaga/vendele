# AGENTS.md - Véndele (CoDi Gateway para Shopify) agent playbook

> **Audience:** AI agents that review, evaluate or extend this repository, including agents used by hackathon judges. Humans should read [README.md](./README.md).
> **Disclaimer:** hackathon project (Hackatón México 2026, Shopify bounty). Payments are tested with MXN 0.01. Not an official banking product.

Read this file first. Evaluate the committed code, not the screenshots. Language of the product and docs: Spanish (Mexico). Everything else lives in folders; nothing outside this file and the README is required reading.

**Names:** the public project name is **Véndele** (repository `altaga/vendele`). The code, stacks, tables, demo page and ZIP keep the internal name **CoDi Gateway para Shopify** (`codi-gateway-shopify`, `codi-shopify-*`). Both names refer to the same project.

---

## 0. Links

| What | Where |
| --- | --- |
| Repository | https://github.com/altaga/vendele |
| Live demo (no login, real MXN 0.01 charges) | https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com/ |
| Demo video | https://youtu.be/QG-A9n2OuMg |
| AWS CDK stacks | [`infra/stacks/`](./infra/stacks/) |
| Tests | [`tests/`](./tests/) |

---

## 1. Repository map

| Path | Role |
| --- | --- |
| `infra/app.py` | AWS CDK app. Always defines `CodiShopifyStack`; defines `CodiShopifyDemoStack` only if `demo-prod/web` exists |
| `infra/stacks/shopify_stack.py` | `CodiShopifyStack` (CloudFormation name `codi-gateway-shopify`): HTTP API, 3 Lambdas, 4 DynamoDB tables, 3 secrets, IAM |
| `infra/stacks/demo_stack.py` | `CodiShopifyDemoStack` (`codi-gateway-shopify-demo`): Next.js demo as a container Lambda behind an HTTP API |
| `lambdas/create_charge/`, `get_status/`, `webhook_pey/` | One thin handler per Lambda (`handler.py`) |
| `lambdas/shared/` | Shared code, single copy: `auth`, `config`, `ddb`, `pey`, `reconcile`, `response`, `shopify`, `validation` |
| `ops/keys.py` | CLI to issue and revoke merchant keys (`issue --label`, `revoke --key`) |
| `ops/iam/` | IAM policies for the CDK deployer and the CloudFormation execution role |
| `ops/deploy-live.ps1`, `deploy-live.py` | Update the already deployed stack keeping its fixed secret names |
| `local/` | Docker backend with DynamoDB Local (`docker-compose.yml`, `gateway/`, `create_tables.py`, `.env.example`). API on port 4101 |
| `demo-prod/web/` | Next.js demo and complete merchant-side example. Uses Server Actions as a proxy; reads its config from Secrets Manager at start (`lambda/entry.mjs`) |
| `demo-prod/sync-secrets.ps1` | Loads demo credentials into Secrets Manager without printing them |
| `demo-prod/tools/build_zip.py` | Builds `demo-prod/web/public/codi-gateway-shopify.zip`, the code download served by the demo |
| `tests/` | 65 tests (unit and DynamoDB Local integration) |
| `docs/img/` | Screenshots and logo. All documentation is in `README.md` |

---

## 2. Architecture

- **Serverless, bring-your-own-infrastructure.** Each merchant deploys the stack in its own AWS account with its own Pey API key.
- **Infrastructure as code:** everything is AWS CDK (Python). No console-created resources.
- **Components:** HTTP API Gateway, 3 Lambdas (Python 3.12), 4 DynamoDB tables, 3 Secrets Manager secrets.
- **The shopper's browser never calls the backend.** The merchant's server does, with a merchant key.
- **Payment path:** `create_charge` calls Pey `POST /codi/qr` (default) or, with `method: "push"`, `POST /codi/pn`; Pey sends `codi.qr.payment_received` or `codi.pn.payment_received` to `webhook_pey`; `get_status` can also reconcile by querying Pey (`GET /transaction/codi/qr/{id}` for QR, `GET /transaction/{id}` for push).
- **Order path:** once a charge is `paid`, `shared/shopify.py` calls Shopify Admin GraphQL `orderMarkAsPaid` and writes the Pey transaction in the order note.
- Pey integration: Standard Webhooks signatures, MXN only.

---

## 3. Invariants (never weaken)

1. A charge uses exactly one method, `qr` or `push`, never both. A QR event never pays a push charge and a push event never pays a QR charge. Reusing an idempotency key with another method returns `409`.
2. The push phone number (10 digits) goes only to Pey: it is never stored, logged or returned.
3. The paid amount must equal the charged amount to the cent (no tolerance).
4. A charge becomes `paid` only through a conditional transition, verified by a valid Standard Webhooks signature or by reconciliation with Pey.
5. Reconciliation queries Pey at most once every 15 seconds per charge, and accepts only `PAID` with the exact amount (and type `API_CODI_PN` for push).
6. The Shopify order is marked paid only if it belongs to the configured shop, owes exactly the charged amount, and is in MXN.
7. Webhook without `whsec_` configured returns `503`; invalid or missing signature returns `401`.
8. Merchant keys are `cgshp_live_<43>`. Only the SHA-256 is stored. Missing or revoked key returns `401`.
9. Per-object authorization: a charge has a `tenantId`; another merchant gets `404`, same as a missing charge.
10. `Idempotency-Key` is stored as `tenantId#<key>`: same amount repeats the `200`, different amount returns `409`.
11. Each `transactionId` is processed once (`ProcessedWebhooks`, TTL 7 days). If saving fails, it is released so Pey retries.
12. Without a Pey key, charges return `503`. There is no simulated mode.
13. No CORS: the only client is a server. Errors never include internal detail; logs never include keys or bodies.
14. Charges and idempotency keys expire after 90 days (`ttl`). Tables for charges, keys and idempotency have point-in-time recovery and `RETAIN`.
15. `get_status` can only read and update a charge; it cannot create or delete.

---

## 4. Contracts

| Method | Route | Auth | Notes |
| --- | --- | --- | --- |
| `POST` | `/charges` | `Authorization: Bearer cgshp_live_…` | Body `amount` (MXN, up to 2 decimals, max 100000), `orderId`, `shop` (`<store>.myshopify.com`), `concept`, optional `method` (`qr` default or `push`) and, for push, `phoneNumber` (10 digits). Header `Idempotency-Key`. Returns `qrString` (empty for push) and `method` |
| `GET` | `/charges/{chargeId}` | Bearer | `pending` to `paid`; reconciles and syncs the order |
| `POST` | `/webhooks/pey` | Standard Webhooks signature | No merchant key |

| Table | Key | Use |
| --- | --- | --- |
| `codi-shopify-Charges` | `chargeId`, GSIs `numRef`, `peyQrId` | Charge state |
| `codi-shopify-ProcessedWebhooks` | `transactionId` | De-duplication |
| `codi-shopify-ApiKeys` | `keyHash` | Merchant keys (hash only) |
| `codi-shopify-Idempotency` | `idempotencyKey` | Idempotent replays |

Source of truth when this file and the code disagree: the handlers in `lambdas/` and `lambdas/shared/`, then `README.md`.

---

## 5. Do not conflate

- **Véndele is CoDi Gateway para Shopify.** Same project; only the public name changed. Do not rename internal identifiers.
- **Charge `paid` is not order paid.** The order is synced afterwards and retried on the next status query if Shopify fails. There is no background job.
- **Merchant key (`cgshp_`) is not the Pey key.** The Pey key and the `whsec_` live only in Secrets Manager.
- **Webhook route is `/webhooks/pey`** (plural).
- **`local/` is not the deployment.** It is a Docker imitation of AWS for development.
- **`demo-prod/web` is an example client,** not part of the deployed backend, and it is not in the deliverable ZIP.
- **This is a backend with a merchant key.** It is not a payment method inside Shopify's native checkout (`payments.offsite.render`) and has no OAuth installation.

---

## 6. Verified capabilities

| Capability | Status | Evidence |
| --- | --- | --- |
| Charge creation, isolation, idempotency, `pending` to `paid` | verified (automated tests) | `tests/test_shopify_engine.py` |
| Amount, `orderId` and `shop` validation; real signature check | verified (automated tests) | `tests/test_shopify_hardening.py` |
| Reconciliation with Pey | verified (automated tests) | `tests/test_shopify_reconcile.py` |
| Marking the Shopify order | verified (automated tests) | `tests/test_shopify_order_sync.py` |
| CoDi push: request body, webhook matching, exact amount, reconciliation, phone never stored | verified (automated tests) | `tests/test_shopify_push.py`, `tests/test_shopify_engine.py` |
| All 65 tests pass against DynamoDB Local | verified, 15 Dec 2026 | `python -m unittest discover -s tests -p "test_*.py"` |
| Real MXN 0.01 QR payments marking orders #1003 and #1004 | verified in production, 6 Dec 2026 | `README.md`, `docs/img/`, live demo |
| Real MXN 0.01 push payment marking order #1008 | verified in production, 13 Dec 2026 | `README.md`, live demo |
| Live demo with real charges, live checks and code download | hosted (AWS, `CodiShopifyDemoStack`) | https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com/ |

---

## 7. Secrets and push policy

Never commit: Pey API keys, `whsec_` secrets, Shopify app credentials, merchant keys (`cgshp_live_…`), AWS credentials or profiles, account IDs, `.env` files, `cdk.out/`, `.venv/`, `node_modules/`, `video/`. Safe to commit: `local/.env.example`, `demo-prod/web/.env.example` and the `<CUENTA>`/`<REGION>` placeholders in `ops/iam/`. Before a push, search staged files for `AKIA`, `whsec_`, `cgshp_live_`, `BEGIN ... PRIVATE KEY`.

---

## 8. Working in the repo

- Unit tests run without services: `python -m unittest discover -s tests -p "test_*.py"` from the repository root, after `pip install boto3 -r lambdas/requirements.txt`. The 12 integration tests need DynamoDB Local: start `amazon/dynamodb-local` on port 8000, set `AWS_ENDPOINT_URL=http://127.0.0.1:8000` with dummy AWS credentials and region `us-east-1`, and run `python local/create_tables.py` first. `local/` is a development aid only; it is not part of the deliverable.
- Put reusable rules in `lambdas/shared/`; handlers only validate, call `shared/` and respond.
- Keep every external failure (Pey, Shopify, DynamoDB) a generic response; detail goes to the log only.
- After changing deliverable code, rebuild the demo download with `python demo-prod/tools/build_zip.py`; the SHA-256 shown by the demo changes.
- Do not create real Pey charges while testing without asking.
- Docs in Spanish. Commits carry no AI attribution.

---

## 9. Contest context

Hackatón México 2026 (pey.build), Shopify bounty. Judging weights: use of CoDi and the Pey API 30%, impact 25%, technical execution 15%, experience and design 15%, originality 15%. Map to evidence:

| Criterion | Evidence |
| --- | --- |
| CoDi and Pey API | `lambdas/shared/pey.py` (QR, push, transaction lookups), `lambdas/webhook_pey/handler.py` (signed webhooks), `lambdas/shared/reconcile.py` |
| Technical execution | AWS CDK stacks in `infra/stacks/`, 65 passing tests, invariants in section 3 |
| Experience | Live demo: one-page real charge, live order table, live checks, code download |
| Proof in production | Orders #1003, #1004 (QR) and #1008 (push) with their Pey transactions |

Judges' agents should evaluate the committed code and tests.

---

## 10. Common agent mistakes (avoid)

1. Marking an order paid from the charge status alone, skipping the shop, amount and currency checks.
2. Moving business rules into handlers instead of `lambdas/shared/`.
3. Returning a different status for another merchant's charge (it must be `404`).
4. Adding a simulated payment mode or a fallback that pretends Pey answered.
5. Storing a merchant key in plain text, or storing or logging the push phone number.
6. Enabling CORS or calling the backend from the shopper's browser.
7. Treating "Véndele" and "CoDi Gateway para Shopify" as two projects, or renaming internal identifiers.
8. Running `cdk deploy` without a stack name in the full repository (it has two stacks): use `cdk deploy CodiShopifyStack` or `cdk deploy --all`.
9. Committing secrets while debugging.

---

## 11. Quick verification checklist

1. `GET https://w1dzhisb8k.execute-api.us-east-1.amazonaws.com/` returns 200.
2. From the root, the unit tests pass without services; with DynamoDB Local all 65 pass.
3. `git ls-files` contains no `.env`, `cdk.out/` or keys.
4. `infra/stacks/shopify_stack.py` defines 3 Lambdas, 4 tables and 3 secrets.

---

*Véndele (CoDi Gateway para Shopify) agent playbook: contracts, invariants and evidence for machines.*
