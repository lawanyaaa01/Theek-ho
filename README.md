# TheekHo

A colourful web app for the weeks after a hospital visit. It turns prescriptions from every hospital into one simple day: which tablet now, what to eat, where to buy it, when to go back.

**Start here: [docs/SETUP.md](docs/SETUP.md)** takes you from this folder to a live site.

| Who | What is there |
|---|---|
| Patient | Today's tablets around their own meal times, medicines and strips left, a thali check, recipes that fit their medicines and allergies, BP, sugar and wound tracking, appointments with reminders, the nearest pharmacy with everything in stock, a health passport, an emergency QR card, a fridge chart, bigger letters |
| Family | The people they look after, and who has not answered a reminder |
| Hospital staff | Photograph a prescription, compare it line by line, see clashes with other hospitals, start a page for a patient without a phone |
| Doctor | All of that, plus the decision on serious cautions, notes, and limits for one patient |
| Pharmacist | Stock by file, by line or straight from billing software, and requests from patients |
| Admin | Approves doctors, staff and pharmacists |

```
frontend/   Next.js, goes on Vercel
backend/    FastAPI, goes on Render
docs/       SETUP, ARCHITECTURE, API
render.yaml Render setup
```

All four doors on the first page open a demo with made-up people. Demos are deleted after a day.

TheekHo helps people follow what their doctor wrote. It does not give medical advice. Read "Before real patients" in the setup guide before using it for real care.
