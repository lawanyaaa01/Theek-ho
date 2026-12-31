# How it works

```
 Browser ──HTTPS──▶ Vercel (Next.js)
                      │  passes /api/v1/* on, so the sign-in cookie stays first-party
                      ▼
                    Render load balancer
                      ▼
                    FastAPI (1..n copies, no state in memory) ──▶ Gemini
                      │            │            │         └────▶ R2 (files)
                      ▼            ▼            ▼
                  PostgreSQL    MongoDB       Redis
                  the truth   loose JSON   cache, limits, queue
                                                │
                                                ▼
                                       worker (reads papers and stock files, reminders)
```

## Layers

| Layer | Folder | Knows about | Never does |
|---|---|---|---|
| Endpoint | `routers/` | HTTP: paths, status codes, cookies | Business rules |
| Service | `services/` | Rules of the app | HTTP responses |
| Data | `models.py`, `db.py` | Tables and connections | Decisions |
| Shapes | `schemas.py` | What goes in and out | Database work |

**Dependency injection.** Endpoints ask for what they need: `db: DbSession`, `user: CurrentUser`, `allow(permission)`, `allow_for_patient(permission)`. FastAPI supplies it. Tests swap Gemini for a fake in one place.

## Who may do what (RBAC)

`backend/app/permissions.py` is the only place that decides. Every endpoint names one permission, and `tests/test_roles.py` checks the borders between roles.

| | Patient | Family | Hospital staff | Doctor | Pharmacist | Admin |
|---|---|---|---|---|---|---|
| Own pages, choosing who sees them | ✓ | | | | | |
| See a patient's records | own | linked | linked | linked | | |
| Add readings | ✓ | ✓ | ✓ | ✓ | | |
| Add a prescription, report or check | ✓ | | ✓ | ✓ | | |
| Start a page for a new patient | | | ✓ | ✓ | | |
| Go ahead despite a serious caution | warned | | | ✓, with a written reason | | |
| Write notes, set limits | | | | ✓ | | |
| Pharmacy stock and requests | | | | | own shop | |
| Approve accounts | | | | | | ✓ |

- **Linked** means the patient gave a one-use code. Access can end after a day, after 30 days, or when the patient stops it.
- A person without access gets "not found", so nobody can test whether someone is a patient.
- The admin approves accounts and sees no patient. A pharmacist sees a request, not a record.
- Every opening of a record is written down, and the patient can read the list.

## A prescription, from photo to reminder

1. Staff photograph it. The file goes to object storage and only its path to PostgreSQL. The API answers `202`.
2. The worker asks Gemini to read it into fixed JSON.
3. Staff compare every line with the paper. **Nothing starts until a person has done this.**
4. Our own code compares it with everything the patient already takes, from every hospital: the same ingredient twice, a serious pair, an allergy.
5. A serious finding stops staff. The paper waits, linked doctors are told, and a doctor either changes it or writes why it is right.
6. Doses follow the patient's own breakfast, lunch and dinner times.

A replaced medicine is stopped, not deleted. Its history stays in the passport and the summary.

## The large pharmacy database

The problem: thousands of shops, each with thousands of changing lines, and a patient who needs an answer now.

**We never ask pharmacies during a search.** They send changes to us, and we answer from one table built for this one question.

| Step | How |
|---|---|
| In | CSV files are read by the worker in batches of 1,000. Billing software sends only changed lines, up to 5,000 a call |
| One name for all brands | Each line gets a key, `ingredient|strength`. "Glycomet 500 mg" and "Metformin 500 mg" get the same key |
| Out | A map index finds shops within 3 km, then 10, then 30. A second index on shop and key reads only the needed lines |
| Repeat | The same search is kept in Redis for 60 seconds |
| Honest | Stock older than 24 hours is not shown. The page says how old the rest is |

**Measured** on our test machine with 20,000 pharmacies and 5,000,000 lines (625 MB):

| | Middle | Slowest 5% take at least |
|---|---|---|
| One search at a time | 7 ms | 9 ms |
| 20 searches at once | 85 ms | 158 ms |

That is the database part only. A small free server and the distance to it add more.

**Next steps when it grows:** a read copy of the database for searches, then splitting the stock table by region, because nobody in Mumbai needs a shop in Delhi. Neither changes the API.

## The health passport

One page with allergies, conditions, what is taken now, what was *really* taken in 30 days, papers from every hospital, reports and readings. The patient owns it.

- **Another hospital using this app:** the patient shows a QR code. Access can end by itself after a day.
- **Another hospital's own software:** a FHIR R4 file, the format India's ABDM is built on.
- **An emergency:** a separate QR card with only blood group, allergies, conditions, medicines and who to call. It opens without signing in, so it holds no address or papers. The patient sees each opening and can cancel the card.

## CAP theorem: a choice per kind of data

When the network between servers breaks, a system must give up either consistency (everyone sees the same thing) or availability (everyone gets an answer). We decide by asking what a wrong answer would cost.

| Data | Where | Choice | Why |
|---|---|---|---|
| Doses, medicines, stock, accounts, care links | PostgreSQL | **Consistency.** Show an error instead of a guess | A stale "not taken" could lead to a double dose |
| AI's raw reading of a paper, access log | MongoDB, majority writes | **Consistency**, with a loose shape | The JSON changes with each paper and prompt |
| Cache of predictions, rate limits | Redis | **Availability.** If Redis is down, carry on without | A missing cache is slower, not wrong |
| Pharmacy search | PostgreSQL copy + Redis | **Availability.** Up to a minute old, with its age shown | An old count costs a phone call, not health |
| Asking a pharmacy to keep a medicine | PostgreSQL | **Consistency.** Rows are locked and a person at the shop says yes | Two people must not be promised the last strip |
| Waiting jobs | Redis | If Redis is down, say so and offer typing by hand | A lost job must not look finished |

Two more rules protect doses. `PUT /doses/{medicine}/{day}/{slot}` can be sent twice with the same result, and a unique key allows only one row per dose. The row is locked while stock changes.

## Scaling

- **Load balancing.** The API keeps nothing in memory between requests, so a load balancer can spread requests over several copies. The free plan allows one. On a paid plan, raise the instance count.
- **Caching.** Predictions are cached for 6 hours under a hash of the counts. The catalogue is loaded once per process. SWR caches in the browser.
- **Queue.** Reading a paper takes seconds, so the API answers `202` and a worker does it. Failed jobs run up to 3 times, then move to `jobs:failed`. Every job is safe to run twice.
- **Own worker.** On a paid plan set `RUN_WORKER_IN_API=false` and start a second service with `python -m app.worker`.
- **Connections.** Each copy opens up to 10 PostgreSQL connections. Many copies need Neon's pooled address, which works as is.

**What to fix first when it grows.** Migrations run when a copy starts, so with several copies move `alembic upgrade head` to a release step. When a worker starts, it also takes back jobs marked as running, which with many workers can repeat a job.

## Security

| Topic | What is done | Where |
|---|---|---|
| HTTPS | Vercel and Render provide TLS. HSTS is on. The PostgreSQL link uses TLS when its URL asks for it | `next.config.ts`, `db.py` |
| JWT | 15-minute access token, kept in memory only. Issuer, audience and expiry are checked | `services/security.py` |
| Staying signed in | One-time refresh token in an `httpOnly` cookie. Seeing an old one again signs out every device, after 30 seconds of grace for two tabs | `services/accounts.py` |
| Passwords | Argon2 | `services/security.py` |
| CORS | Only the addresses in `CORS_ORIGINS` | `main.py` |
| Rate limits | Sign-in 30 a minute per address and 10 in 5 minutes per email. AI 20 an hour per person, plus a daily cap | `routers/`, `gemini.py` |
| Input | Pydantic checks every field. Files are checked by size and first bytes, not by name | `schemas.py`, `storage.py` |
| Secrets | Environment only. The API will not start without them | `config.py` |
| Least privilege | One permission per endpoint, one-use care codes that can expire, approved accounts, a container that is not root, bucket-only and database-only keys | `permissions.py`, `dependencies.py`, `Dockerfile` |
| Logs | JSON with a request id. No bodies, no names, no medicines | `logs.py` |

The visitor's address comes from a header the proxies set. Someone calling Render directly could fake it, which is why sign-in is also limited per email.

## Where AI is used, and where it is not

| Job | Gemini sees | If it fails |
|---|---|---|
| Read a prescription or discharge paper | The paper | Type it in. A person confirms every line anyway |
| Name foods in a photo | The photo, which is not saved | Tap the foods |
| Predict which time may be missed | Counts only, no names | A simple rule |
| Suggest one new recipe | Diet, foods to leave out. No name | The 16 written recipes still work |

A new recipe is shown only if our own code finds every ingredient allowed.

**Food, side-effect, mixing, allergy and reading cautions never come from AI.** The medicine ones come from `backend/app/data/catalog.json`, where each has a link to its source. A made-up caution, or a missing one, could hurt someone.
