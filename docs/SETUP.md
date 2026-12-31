# Put TheekHo online, step by step

You will connect seven services. All have a free plan. Do them in this order, because later steps need values from earlier ones.

| Step | Service | What it does | What you copy from it |
|---|---|---|---|
| 1 | GitHub | Holds the code | – |
| 2 | Google AI Studio | Gemini | `GEMINI_API_KEY` |
| 3 | Neon | PostgreSQL (SQL) | `DATABASE_URL` |
| 4 | MongoDB Atlas | MongoDB | `MONGO_URL` |
| 5 | Cloudflare R2 | Uploaded papers | four `STORAGE_…` values |
| 6 | Render | Runs FastAPI and Redis | the API address, `CRON_SECRET` |
| 7 | Vercel | Runs Next.js | the website address |
| 9 | cron-job.org | Starts the reminders | – |

Keep a private note open while you work and paste each value into it. **Never put these values in the code, in GitHub or in a chat.** Button names on these sites change now and then, so look for the closest match.

Steps 8 to 11 set up the admin, the reminders and the pharmacies.

To see only the website and the demo, you can skip steps 2 and 5. The app still runs: use the sample paper, tap the foods, and the prediction uses a simple rule.

---

## 0. Try it on your own computer first (recommended)

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/), [Node.js 22](https://nodejs.org) and [Python 3.13](https://www.python.org/downloads/).

**Backend.** Open a terminal in the unzipped folder:

```bash
cd backend
cp .env.example .env
```

On Windows PowerShell, use `copy .env.example .env`.

Make two different secrets. Run this twice:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Open `.env` and paste the first after `JWT_SECRET=` and the second after `CRON_SECRET=`. Leave the rest empty for now. Then:

```bash
docker compose up --build
```

Open <http://localhost:8000/health/ready>. You want `ok` three times. The API list is at <http://localhost:8000/docs>.

**Frontend.** Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:3000> and press a door.

---

## 1. GitHub

1. Make a new **private** repository, for example `theekho`.
2. In the unzipped folder:

```bash
git init
git add .
git status
```

3. Look at the list. `.env` must **not** be in it. Then:

```bash
git commit -m "First version"
git branch -M main
git remote add origin https://github.com/YOUR-NAME/theekho.git
git push -u origin main
```

## 2. Gemini key (Google AI Studio)

1. Open <https://aistudio.google.com/apikey> and sign in.
2. Press **Create API key** and copy it. This is `GEMINI_API_KEY`.

> **Read this before anyone uploads a real paper.** On Gemini's free tier Google may use what you send to improve its products, and people may read it. Its terms also say not to use the API for clinical practice or medical advice, and that apps using it are for people over 18. So use **made-up papers only**. See "Before real patients" at the end.

## 3. PostgreSQL (Neon)

1. Sign up at <https://neon.com> and create a project. Choose the **Singapore** region, to be near Render.
2. Press **Connect** and copy the connection string. It looks like `postgresql://name:password@ep-….aws.neon.tech/neondb?sslmode=require`.
3. This is `DATABASE_URL`. Paste it exactly as it is. The tables, and the two PostgreSQL extensions that measure distance (`cube` and `earthdistance`), are created on the first start.

Why not Render's own free Postgres? It expires after 30 days.

## 4. MongoDB (Atlas)

1. Sign up at <https://www.mongodb.com/cloud/atlas/register> and create a **Free** cluster in Singapore if offered.
2. **Database Access → Add user.** Pick a user name and let it generate a password. Under privileges, choose a specific privilege: `readWrite` on the database `theekho`. That is all the app needs.
3. **Network Access.** Render's addresses must be let in. You get them in step 6 (your service → **Connect → Outbound**). Until then add `0.0.0.0/0`, and **replace it with Render's addresses after step 6**.
4. **Connect → Drivers** and copy the string. Replace `<db_password>` with the password. This is `MONGO_URL`:
   `mongodb+srv://USER:PASSWORD@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority`

If the password has characters like `@` or `/`, generate one with only letters and numbers.

## 5. File storage (Cloudflare R2)

1. Sign up at <https://dash.cloudflare.com>, open **R2 Object Storage** and turn it on. It has a free allowance, but Cloudflare may ask for a payment method. Check before you agree.
2. **Create bucket**, name it `theekho-papers`. Leave public access **off**.
3. **Manage API tokens → Create API token.** Permission **Object Read & Write**, limited to **only this bucket**.
4. Copy:

| Setting | Value |
|---|---|
| `STORAGE_BUCKET` | `theekho-papers` |
| `STORAGE_ENDPOINT_URL` | `https://YOUR-ACCOUNT-ID.r2.cloudflarestorage.com` |
| `STORAGE_ACCESS_KEY_ID` | the Access Key ID |
| `STORAGE_SECRET_ACCESS_KEY` | the Secret Access Key (shown once) |

Any store that speaks S3 also works. If you skip this step, uploads go to Render's own disk, which is wiped at every restart.

## 6. Backend and Redis (Render)

### The quick way: Blueprint

1. Sign up at <https://render.com> and connect GitHub.
2. **New → Blueprint**, choose your repository. Render reads `render.yaml` and offers `theekho-api` and `theekho-redis`.
3. It asks for the values you collected. For `CORS_ORIGINS` type `https://example.com` for now.
4. Press **Apply**. `JWT_SECRET` and `CRON_SECRET` are made for you.

### The same thing by hand

1. **New → Key Value.** Name `theekho-redis`, plan Free, region Singapore, Maxmemory policy **noeviction**. Copy its **Internal** URL.
2. **New → Web Service**, choose your repository.

| Field | Value |
|---|---|
| Language | Docker |
| Root Directory | `backend` |
| Region | Singapore |
| Instance type | Free |
| Health Check Path | `/health/live` |

3. Add these under **Environment**:

| Name | Value |
|---|---|
| `ENVIRONMENT` | `production` |
| `DATABASE_URL` | from step 3 |
| `MONGO_URL` | from step 4 |
| `REDIS_URL` | the Internal URL |
| `JWT_SECRET` | a new 48-character secret (command in step 0) |
| `CRON_SECRET` | another new one, not the same |
| `CORS_ORIGINS` | `https://example.com` for now |
| `GEMINI_API_KEY` | from step 2 |
| `STORAGE_…` | the four values from step 5 |

### Check it

Copy the address at the top, such as `https://theekho-api.onrender.com`, and open it with `/health/ready` at the end.

| You see | Meaning |
|---|---|
| `ok` three times | Everything is connected |
| `"postgres": "not reachable"` | Check `DATABASE_URL` |
| `"mongodb": "not reachable"` | Check the password and Network Access in step 4 |
| `"redis": "not reachable"` | Use the Internal URL, same region |
| The page never opens | Open **Logs**. A missing setting is named there |

Now go back to step 4 and replace `0.0.0.0/0` with Render's outbound addresses.

## 7. Website (Vercel)

1. Sign up at <https://vercel.com>, **Add New → Project**, choose your repository.
2. Set **Root Directory** to `frontend`. Vercel should recognise Next.js.
3. Add one environment variable: `API_ORIGIN` = your Render address, **with no slash at the end**.
4. Press **Deploy** and copy the address, such as `https://theekho.vercel.app`.
5. Back on Render, set `CORS_ORIGINS` to that address and save.

If you change `API_ORIGIN` later, you must **redeploy**, because it is read while the site is built.

## 8. Make yourself the admin

Doctors, hospital staff and pharmacists cannot see or do anything until an admin approves them. You make the first admin from your own computer, so there is no hidden web page for it.

With Docker running, in the `backend` folder (it uses the `.env` you made in step 0):

```bash
docker compose run --rm --no-deps -e DATABASE_URL="YOUR-NEON-ADDRESS" api python -m app.create_admin
```

It asks for an email, a name and a password of at least 12 characters. Sign in on the website with them. You see the **New accounts** page: look up each registration number with the medical or pharmacy council, then press Approve.

## 9. Reminders (cron-job.org)

A free Render server sleeps after 15 minutes without visitors, so something outside has to wake it. Reminders follow each patient's own meal times, so the timer must run through the day.

1. Sign up at <https://cron-job.org> and create a job.

| Field | Value |
|---|---|
| URL | `https://YOUR-API.onrender.com/api/v1/internal/reminders` |
| Method | `POST` (under Advanced) |
| Header | `X-Cron-Secret` = your `CRON_SECRET` (Render → Environment) |
| Time zone | Asia/Kolkata |
| Schedule | every 15 minutes, from 6 in the morning to 11 at night |

As a cron line that is `*/15 6-23 * * *`.

2. Press **Test run**. `202` means it worked. `403` means the secret is wrong.

The first call in the morning may time out while the server wakes. The next one works.

**Will the free plans cover it?** By our estimate, yes: about 560 of Render's 750 hours, and about 50 of Neon's 100 compute hours a month. Look at both dashboards after the first week. If Neon runs high, use every 30 minutes; tablet reminders then come up to 30 minutes late.

| Reminder | When |
|---|---|
| Tablets | At the meal time, 30 minutes before or 30 minutes after, as the paper says. Once more after 15 minutes. Then the family is told |
| Appointments | 8 am three days before, 9 pm the evening before, 8 am the same day |
| Missed appointments | 8 am the next day "Did you go?", then the family is told a day later |
| BP, sugar, dressing | From 8 am on the day it is due |
| Buy more | Once, when a strip is about to run out |

To change the appointment times, edit `REMINDER_PLAN` in `backend/app/services/visits.py`.

**Add to my phone calendar** on the Appointments page works without this timer. It does not follow later changes, so add it again after moving an appointment.

## 10. Reminders on the phone's screen (optional)

Without this step, reminders still appear under the bell inside the app.

```bash
npx web-push generate-vapid-keys
```

On Render add `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` and `VAPID_CONTACT` (`mailto:you@example.com`). Keep these keys: new ones switch off everyone's reminders. On an iPhone, the person must first add the site to their Home Screen.

## 11. Pharmacies and their stock

A pharmacist makes an account ("I run a pharmacy"), you approve it, and they fill in **Your shop** and press the location button. Stock then comes in one of three ways:

1. **A CSV file** exported from their billing software, up to 50,000 lines. The first row must be exactly this:

```
name,strength,quantity,price
Glycomet,500 mg,400,2.10
```

   Quantity is the number of **tablets**, and price is for **one tablet** in rupees.

2. **One line at a time** on the same page.
3. **From their billing software**, on its own. On the pharmacy page press the button for a key, then have the software send changed lines:

```bash
curl -X POST https://YOUR-API.onrender.com/api/v1/pharmacy-desk/stock/push \
  -H "X-Pharmacy-Key: THE-KEY" -H "Content-Type: application/json" \
  -d '{"lines":[{"name":"Glycomet","strength":"500 mg","quantity":380,"price_rupees":2.10}]}'
```

Stock older than 24 hours is hidden from patients, so it must be sent at least once a day.

There are no real pharmacies in the app yet. The demo has four made-up ones. Real ones have to agree to share their stock.

## 12. Final check

Use the four demo doors on the first page. Everybody in them is made up.

1. **Patient.** The first load can take about a minute. Mark a tablet as taken, then undo it.
2. Food: put grapefruit on the thali. Then **What can I eat?** and open a recipe.
3. Track: save a blood pressure of 186 / 110 and read what it says.
4. Pharmacy: press **Keep it for me**.
5. Passport: make the emergency card and scan it with another phone.
6. In a private window, **Hospital staff**: open Ramesh, Add prescription, use the sample. It finds two serious cautions and will only let staff send it to a doctor.
7. **Doctor**: the same sample asks for a written reason first.
8. **Pharmacy**: answer the waiting request.
9. Make a real doctor account. It must wait until you approve it as admin.
10. Photograph a prescription **you made up**, to test Gemini.

---

## Free plan limits to know

These were read from each provider's site in December 2026. Check them again before you rely on them.

| Service | Limit |
|---|---|
| Render web | Sleeps after 15 minutes, about a minute to wake, 750 hours a month |
| Render Key Value | In memory only: a restart empties the cache and the waiting jobs |
| Neon | 1 GB, 100 compute hours a month, sleeps after 5 minutes. In our test 5 million stock lines took 625 MB, so plan to pay well before that |
| Atlas Free | One free cluster per project, shared speed, about 512 MB |
| R2 | 10 GB a month |
| Gemini | Free requests are limited per minute and day. AI Studio shows your numbers |

`GEMINI_CALLS_PER_DAY` (200 unless you change it) is your own cap for all users together.

## Before real patients

This is a working project, not a medical product. Before anyone uses it for real care:

- A pharmacist or doctor must review every line of `backend/app/data/catalog.json`. It has 23 medicines, so most prescriptions will hold one it does not know. Brand names were not checked against a source.
- Someone fluent must check the Hindi and Marathi text.
- Do not send real papers to Gemini's free tier. Get a paid plan or another agreement that allows health data, and re-read the terms on medical use.
- Take legal advice on India's Digital Personal Data Protection Act: consent, deletion, and where data is kept.
- Approving an account is only as good as your check. Decide who does it and how they look up a registration number.
- A dietitian must review `backend/app/data/recipes.json`. The recipes are everyday food, not a medical diet.
- A doctor must agree with the blood pressure, sugar and wound advice in `backend/app/services/reading_advice.py`. The ranges come from the American Heart Association, CDC, American Diabetes Association and MedlinePlus.
- The copy for hospital software uses the FHIR R4 format that India's ABDM is built on. It has not been run through an official validator. To exchange records through ABDM you must register with the National Health Authority.
- There is no password reset or email check yet.
- Move to paid plans. A server that sleeps cannot promise a reminder.
- Check that the name TheekHo is free to use. It is a placeholder. Change it in `frontend/lib/site.ts`.

## If something goes wrong

| Problem | Try |
|---|---|
| "We could not reach the server" | Wait a minute and press Try again. Then check `API_ORIGIN` has no slash at the end, and redeploy |
| "We could not read this paper" | Check `GEMINI_API_KEY`, then Render's Logs for `gemini attempt failed` |
| Gemini says status 404 | The model was retired. Set `GEMINI_MODEL` to a current one from <https://ai.google.dev/gemini-api/docs/models> |
| "We could not get your location" | Location needs the `https://` address and permission. A PIN code also works |
| A doctor or pharmacist sees "Thank you" and nothing else | Approve them as admin (step 8) |
| No pharmacy is found | Their stock may be older than 24 hours, or their location is not set |
| Signed out after every reload | Open the site by its Vercel address, not the Render one |
| Every error shows a `request_id` | Search for it in Render's Logs |
