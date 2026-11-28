# Tablely Backend

Flask API for Tablely, organized by feature. Local development uses MySQL Server; MySQL Workbench is the database client. Production is planned for Vercel with TiDB Cloud.

## Current status

Implemented:

- `GET /api/v1/health` and `GET /api/v1/health/database`.
- Authentication: register, email OTP verification and resend, login, logout, and current-user lookup.
- Restaurants: public filtered, sorted, paginated list and details; admin-only create, update, and delete.
- SQLAlchemy models and the initial migration for users, OTPs, restaurants, bookings, favorites, and reviews.
- A consistent JSON response envelope: `{ "success": true|false, "message": "...", "data": ... }`.

Bookings are implemented with verified-account access, user-scoped listing, creation and cancellation. Favorites and reviews are implemented with verified-account access, user-scoped operations and paginated list endpoints. Review creation requires a confirmed booking; restaurant review summaries update when a review is created, changed or removed. Users have user and admin roles; restaurant mutations use the shared admin authorization guard.

## Local setup

From this folder in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set the MySQL credentials, random `SECRET_KEY` and `JWT_SECRET_KEY`, and SMTP credentials in `.env`. Keep `.env` private; it is ignored by Git.

Create the local database in MySQL Workbench if it does not exist:

```sql
CREATE DATABASE tablely_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

Apply the existing schema migration:

```powershell
.\.venv\Scripts\python.exe -m flask --app app:create_app db upgrade
```

## Run the API

```powershell
.\.venv\Scripts\python.exe -m flask --app app:create_app run --debug --port 5001
```

Use another port if `5001` is occupied. Current local checks:

- `http://127.0.0.1:5001/api/v1/health`
- `http://127.0.0.1:5001/api/v1/health/database`

The database health route returns a generic error and does not expose credentials or server details.


Restaurant endpoints (all under `/api/v1`):

- `GET /api/v1/restaurants` accepts `q`, `type`, `location`, `minRating`, `category`, `sort`, `page`, and `pageSize`; it returns only the requested filtered/sorted page in `data.items`, with `page`, `pageSize`, `totalItems`, and `totalPages`.
- `GET /restaurants/<restaurant_id>` ? restaurant details.
- `POST /restaurants` ? create (admin only).
- `PUT /restaurants/<restaurant_id>` ? update supplied fields (admin only).
- `DELETE /restaurants/<restaurant_id>` ? delete when no bookings or reviews reference it (admin only).

The catalog starts empty; add records with an admin session in Postman. Do not include id in the create request: MySQL generates the numeric ID and returns it in the response. Use that ID in later restaurant URLs and restaurant_id references. Mutating cookie-authenticated requests require the CSRF header.

## Database migrations

After changing a model, generate a migration and review it before applying:

```powershell
.\.venv\Scripts\python.exe -m flask --app app:create_app db migrate -m "describe schema change"
.\.venv\Scripts\python.exe -m flask --app app:create_app db upgrade
```

## Authentication and deployment notes

New accounts default to the `user` role. Registration cannot assign `admin`; promote a trusted account manually in MySQL after applying migrations. Auth tokens are placed in an HttpOnly cookie. Cookie-based state-changing requests require the CSRF header. Local cookie settings are for development; configure Secure, SameSite, CORS origins, database credentials, and SMTP secrets for the deployed domains before production.

Never commit `.env`, database credentials, OTP email credentials, signing secrets, or admin credentials. Production uses Vercel Functions with TiDB Cloud. See the Vercel deployment preparation section below.

## Vercel deployment preparation

The repository root is the backend project root. Vercel detects the Flask app from the root `app.py`, which exports the WSGI application as `app`. No custom build command is required. `vercel.json` places Functions in `fra1`, close to the TiDB Cloud cluster in Frankfurt.

In Vercel Project Settings, enable System Environment Variables so the app can distinguish production/preview deployments from local development. Add the following variables in the Vercel dashboard; never commit their values:

- `SECRET_KEY` and `JWT_SECRET_KEY`: separate, long random values.
- `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, and `MYSQL_DATABASE`: TiDB Cloud connection details.
- `FRONTEND_ORIGINS`: exact frontend production domain, plus any preview frontend domains that need cookie-authenticated requests, comma-separated.
- `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USERNAME`, `MAIL_PASSWORD`, and `MAIL_DEFAULT_SENDER`: required for email OTP delivery.
- `JWT_COOKIE_SECURE=true` and `JWT_COOKIE_SAMESITE=None`: required for the separately hosted frontend and API to exchange authentication cookies over HTTPS.

When `VERCEL_ENV` is `production` or `preview`, the app defaults to secure `SameSite=None` cookies and excludes localhost from the CORS allowlist. Local development retains `SameSite=Lax` and the Vite localhost origins. Keep credentialed CORS origins explicit; do not use `*`.

The database connection keeps TLS certificate and identity verification enabled. `MYSQL_SSL_CA` is optional; when it is unset, the connector uses the CA bundle from `certifi`. Do not disable TLS verification.

After importing the backend repository into Vercel, verify `/api/v1/health` and `/api/v1/health/database`, then check the public restaurant list. Do not run schema migrations as part of every deployment; run reviewed migrations as a separate, deliberate operation when the schema changes.

## Bookings API

All booking routes require a signed-in account with a verified email. State-changing requests also require the X-CSRF-TOKEN header matching the csrf_access_token cookie.

- GET /api/v1/bookings lists all the current user's confirmed bookings, including past reservations. Cancelled bookings are omitted; the frontend can filter upcoming bookings for display.
- POST /api/v1/bookings creates a confirmed booking. Required JSON fields: restaurantId (the numeric ID generated by the database), date (YYYY-MM-DD), time (HH:MM), and guests (1-10). Optional: specialRequests (up to 2000 characters). The API supplies the booking ID, user ID, status and timestamps.
- DELETE /api/v1/bookings/<booking_id> cancels an owned booking before its reservation time. The cancelled row remains in MySQL and is omitted from the normal list response.

Unverified-account errors return HTTP 403 with data.code set to email_not_verified. Responses keep the standard success/message/data envelope.

## Favorites API

All favorite routes require a signed-in account with a verified email. State-changing requests also require the X-CSRF-TOKEN header matching the csrf_access_token cookie.

- `GET /api/v1/favorites?page=1&pageSize=6` returns only the current user's saved restaurants/cafes and pagination metadata (`page`, `pageSize`, `totalItems`, `totalPages`).
- `POST /api/v1/favorites` with `{ "restaurantId": 12 }` saves a restaurant. The database-generated restaurant ID is required; duplicate saves are treated as already saved.
- `DELETE /api/v1/favorites/12` removes that restaurant from the current user's favorites. Repeating the delete is safe.

The list response uses the standard success/message/data envelope. Items contain only the restaurant fields needed to render a favorite card plus `favoriteCreatedAt`. A duplicate add returns HTTP 200; a new favorite returns HTTP 201.


## Reviews API

Restaurant review lists are public and paginated. My Reviews and all review mutations require a signed-in, email-verified account. State-changing requests require the X-CSRF-TOKEN header matching the csrf_access_token cookie. A user can create one review per restaurant after making a confirmed (not cancelled) booking.

- `GET /api/v1/restaurants/12/reviews?page=1&pageSize=6` lists public reviews.
- `POST /api/v1/restaurants/12/reviews` with `{ "rating": 5, "comment": "Great service." }` creates a review. `comment` is optional and limited to 500 characters.
- `GET /api/v1/reviews/mine?page=1&pageSize=6` lists only the signed-in user's reviews.
- `PUT /api/v1/reviews/<review_id>` updates `rating` and/or `comment`; only the review owner can update it.
- `DELETE /api/v1/reviews/<review_id>` deletes only the review owner's review.

Review creation, editing and deletion update the restaurant's stored average rating and review count in the same database transaction.
