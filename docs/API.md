# API

Base path: `/api/v1`. The full machine-readable list is in [openapi.json](openapi.json), and at `/docs` on your own computer.

## Shape of every answer

Success:

```json
{ "data": { }, "meta": { } }
```

Failure:

```json
{
  "error": {
    "code": "invalid_input",
    "message": "Please check the marked fields.",
    "fields": { "name": "String should have at least 1 character" },
    "request_id": "9c851d60e5e24724"
  }
}
```

Names are `snake_case`, days are `2026-12-30`, times carry their zone, ids are UUIDs.

| Status | When |
|---|---|
| 200, 201, 202, 204 | Read or changed, created, queued, removed |
| 401, 403, 404, 409 | Not signed in, not allowed, not found, conflict |
| 422, 429, 503 | Wrong input, too many requests, a service is down |

## Endpoints

| Group | Calls |
|---|---|
| Account | `POST /auth/register`, `/auth/login`, `/auth/demo`, `/auth/refresh`, `/auth/logout`, `GET /auth/me` |
| Medicines | `GET /medicines`, `POST /medicines`, `PATCH /medicines/{id}/stock`, `DELETE /medicines/{id}` |
| Doses | `GET /doses?day=`, `GET /doses/history?days=`, `GET /doses/prediction`, `PUT` and `DELETE /doses/{medicine_id}/{due_on}/{slot}` |
| Food | `GET /food`, `POST /food/check`, `POST /food/photo` |
| Side effects | `GET /safety/effects`, `/safety/medicine-names`, `/safety/pairs`, `POST /safety/pairs/check`, `GET` and `POST /safety/symptoms` |
| Appointments | `GET /visits`, `POST /visits`, `PATCH /visits/{id}`, `DELETE /visits/{id}` |
| Questions for the doctor | `POST /questions`, `DELETE /questions/{id}` |
| Sharing | `POST /care/invites`, `/care/invites/accept`, `GET /care/links`, `DELETE /care/links/{id}`, `GET /care/views`, `GET /care/patients`, `POST /care/patients` |
| Pharmacies, for patients | `POST /pharmacies/search`, `GET /pharmacies/areas/{pin_code}`, `GET /pharmacies/orders`, `POST /pharmacies/{id}/orders`, `/pharmacies/orders/{id}/collected`, `/pharmacies/orders/{id}/cancel` |
| Pharmacies, for pharmacists | `GET` and `PUT /pharmacy-desk/pharmacy`, `/pharmacy-desk/stock`, `POST /pharmacy-desk/stock/file`, `/pharmacy-desk/stock/push`, `/pharmacy-desk/api-key`, `GET /pharmacy-desk/stock/imports`, `/pharmacy-desk/orders`, `PATCH /pharmacy-desk/orders/{id}` |
| Emergency card | `GET`, `POST` and `DELETE /emergency-card`, and without signing in `GET /emergency-card/{token}` |
| Admin | `GET /admin/accounts`, `POST /admin/accounts/{id}/approve`, `DELETE /admin/accounts/{id}` |
| Messages | `GET /notifications`, `POST /notifications/read`, `GET /notifications/push-key`, `POST /notifications/push-subscriptions` |
| Timer | `POST /internal/reminders` with the header `X-Cron-Secret` |
| Health (no base path) | `GET /health/live`, `GET /health/ready` |

### About one patient

All start with `/patients/{patient_id}`. A patient writes `me`. Family, staff and doctors use the id, and need access.

| Part | Calls |
|---|---|
| Papers | `POST /papers`, `/papers/sample`, `/papers/check`, `GET /papers/latest`, `/papers/{id}`, `/papers/{id}/file`, `POST /papers/{id}/confirm` |
| Passport | `GET /passport`, `/passport/fhir`, `POST /records`, `GET /records/{id}/file` |
| BP, sugar, wound | `GET /home-checks`, `POST /readings`, `POST /care-tasks`, `DELETE /care-tasks/{id}`, `POST /dressings`, `GET /dressings/{id}/photo` |
| Meals | `GET /meals`, `POST /meals/idea` |
| Profile | `GET` and `PATCH /profile`, `PUT /limits` |
| For the doctor | `GET /summary`, `POST /notes`, `/visits` |

## Example: check a thali

`POST /food/check` with `{ "foods": ["grapefruit"] }`

```json
{
  "data": {
    "results": [
      {
        "food": "Grapefruit",
        "key": "grapefruit",
        "verdict": "avoid",
        "cautions": [
          {
            "medicine": "Amlodipine",
            "verdict": "avoid",
            "why": "It can increase the chance of side effects.",
            "gap": null,
            "source": { "name": "NHS, amlodipine", "url": "https://www.nhs.uk/medicines/amlodipine/" }
          }
        ]
      }
    ],
    "checked_medicines": ["Metformin", "Amlodipine"]
  },
  "meta": {}
}
```

## Example: the prediction

`GET /doses/prediction`. Every insight has the same three parts.

```json
{
  "data": {
    "made_by": "simple_rule",
    "predictions": [
      {
        "slot": "night",
        "risk": "high",
        "noticed": "6 of 13 night reminders were missed in the last 14 days.",
        "why_it_matters": "A time that slips once tends to slip again.",
        "suggestion": "Keep the strip next to something you use at that time, like your water glass."
      }
    ]
  },
  "meta": {}
}
```

## Example: billing software sends stock

`POST /pharmacy-desk/stock/push` with the header `X-Pharmacy-Key`. At most 5,000 lines. Quantity is tablets, price is for one tablet.

```json
{ "lines": [{ "name": "Glycomet", "strength": "500 mg", "quantity": 380, "price_rupees": 2.1 }] }
```

## Outside APIs this app calls

| API | Library | Time limit | Tries |
|---|---|---|---|
| Gemini `generateContent` | `google-genai` | 40 s | 3, waiting about 1 then 2 s, on 429 and 5xx |
| S3 (Cloudflare R2) | `boto3` | 5 s to connect, 20 s to read | 3 |
| Web Push | `pywebpush` | 10 s | 3, through the queue |

The **Directions** button is an ordinary Google Maps link, so it needs no key. The phone's location comes from the browser, only after the person presses a button.

Update `openapi.json` after changing an endpoint:

```bash
cd backend
python -c "import json; from app.main import app; json.dump(app.openapi(), open('../docs/openapi.json','w'), indent=2)"
```
