# LedgerSplit V2 cloud staging

The Vercel Vite project `ledgersplit-v2` uses root directory `frontend`. Its Node.js Function forwards `/api/*` to the fixed V2 Render backend at `https://ledgersplit-b158.onrender.com`. It uses the Vercel-supplied `X-Vercel-Forwarded-For` address, rejects missing or ambiguous addresses, and overwrites the backend's two authenticated proxy headers. Keep Vercel directly internet-facing for this configuration. Browser Origin, Authorization, idempotency and cookie headers reach the existing application checks. API responses are noncacheable. The backend's existing session and financial state remain in PostgreSQL.

## Vercel environment

| Variable | Value |
| --- | --- |
| `LEDGERSPLIT_PROXY_TOKEN` | The shared 64-character lowercase hexadecimal secret. Set as a sensitive server-side variable on the intended V2 deployment environment. |
| `VITE_API_BASE_URL` | `/api` |
| `VITE_GOOGLE_CLIENT_ID` | The public Google OAuth client ID for V2, if enabling Google sign-in. |
| `VERCEL` | Automatically provided as `1` by Vercel. Enable automatic system environment variables. |

Use Node 24, the Vite preset, `npm run build`, and output directory `dist`. Keep the token out of every `VITE_*` variable, public asset, and deployment command line.

## Render environment

Apply these settings only to the V2 Render service.

| Variable | Value |
| --- | --- |
| `APP_ENV` | `production`, which enables Secure cookies and enforces the production configuration checks |
| `DATABASE_URL` | Existing isolated Neon `v2-staging` SQLAlchemy PostgreSQL URL, with TLS and the `postgresql+psycopg` driver |
| `JWT_SECRET_KEY` | Keep the existing strong V2-only secret |
| `LEDGERSPLIT_REQUIRE_PROXY` | `true` |
| `LEDGERSPLIT_PROXY_TOKEN` | The exact sensitive value configured in Vercel |
| `LEDGERSPLIT_ALLOW_DIRECT_METRICS` | `false` |
| `TRUSTED_ORIGINS` | The exact HTTPS origin of the approved V2 Vercel deployment, without a trailing slash. Add other approved V2 origins as comma-separated exact values only. |
| `REFRESH_COOKIE_PATH` | `/api/auth`. The Google challenge cookie automatically uses `/api/auth/google`. |
| `REDIS_ENABLED` | `true` |
| `REDIS_URL` | The Render Key Value internal URL from the V2 instance, in the same workspace and region |
| `REDIS_KEY_PREFIX` | Keep the existing V2-specific prefix. For a fresh V2 instance, use `ledgersplit-v2`. |
| `RATE_LIMIT_ENABLED` | `true` |
| `LEDGERSPLIT_REQUIRE_REDIS_READY` | `true` |
| `DOCUMENT_MAX_BYTES` | `4000000`, applied to both uploads and normalized stored images |
| `GOOGLE_CLIENT_ID` | Same public client ID as Vercel when enabling Google sign-in |
| `PASSWORD_RESET_URL_BASE` | The exact approved V2 frontend origin plus `/reset-password` |
| `EMAIL_PROVIDER` | Set to `brevo` to send password recovery mail over HTTPS. The default is `smtp`. |
| `BREVO_API_KEY` | Server-side Brevo API key. Enter it directly in the V2 backend environment as a secret. |
| `EMAIL_FROM_ADDRESS` | A verified Brevo sender, such as `no-reply@example.com` in a configuration example. |

Keep Render's injected `PORT`. The V2 start command should run Uvicorn with `--host 0.0.0.0 --port "$PORT" --no-proxy-headers --no-access-log`. Retain the existing approved V2 migration procedure. If the Render service inherits the Dockerfile entrypoint, override it for this service so Uvicorn's proxy-header processing is disabled. Leave existing V1 service configuration unchanged.

## After owner approval

1. Confirm both project targets, the stable V2 frontend origin and the isolated Neon branch. Ensure any branch auto-deploy settings follow the approved rollout. Generate a shared secret with a password manager or OS CSPRNG and enter it directly in the two dashboards. Keep it separate from the JWT secret.
2. Publish the approved revision. Deploy the Vercel Function with its server-side settings. Then deploy the matching backend and turn on proxy enforcement in Render. Test as a coordinated cutover. Direct requests to Render business routes should return 403 once enforcement is active.
3. Request `GET /health/ready` directly on Render and through `/api/health/ready` on the approved Vercel origin. With `LEDGERSPLIT_REQUIRE_REDIS_READY=true`, HTTP 200 means that PostgreSQL `SELECT 1` and Redis `PING` both succeeded. The check prints no connection details and touches no Redis keys. Keep Redis external access disabled. A previous deployment's HTTP 200 proves only its existing readiness configuration.
4. Verify a synthetic login, refresh and logout, including Secure/HttpOnly cookie scope and untrusted-Origin rejection. Register the exact approved V2 frontend origin for the existing Google OAuth client before testing Google sign-in. Check a multipart upload smaller than 4 MB, an authorized PNG download, a protected GET with a query string, and a direct request to Render with forged forwarding headers. Use synthetic data only. Confirm the browser never receives the proxy secret. Do not rely on the cloud routing change until these live checks pass.

## Free-tier limits

- Vercel Hobby is for non-commercial personal use. The default Function request and response body limit is 4.5 MB. The 4 MB application limit leaves room for multipart overhead on typical uploads. Existing images larger than the platform limit cannot be proxied by this route. The 20 MiB inbound beta requires a separate platform opt-in and does not remove the response limit. [Vercel Hobby](https://vercel.com/docs/plans/hobby) · [Function limits](https://vercel.com/docs/functions/limitations)
- Render Free can sleep after 15 idle minutes. A cold start can outlast the proxy's 55-second upstream deadline. Allow Render to become ready before retrying a write, and keep its existing idempotency key where supported. Render Free Key Value is nonpersistent. Rate-limit counters can reset on restart; ledger and session authority remain in PostgreSQL. [Render Free limits](https://render.com/docs/free)
- The existing OCR and other asynchronous workers require separate runtime verification. Render Free does not provide a free Background Worker instance. A successful upload alone does not prove OCR is running. Render Free blocks outbound SMTP ports 25, 465 and 587. The Brevo option uses HTTPS and still requires a verified sender and a delivery check. [Render Free limits](https://render.com/docs/free)

## Password recovery email

Keep `EMAIL_PROVIDER=smtp` for local Mailpit. For V2 cloud recovery, verify the sender in Brevo, configure the three backend variables above, and enable **Per-contact pixel tracking consent** in Brevo. Keep tracking for unknown consent off. LedgerSplit sends `contactPixelTrackingConsent: false` and requests `removeTrackingPixel: true`. Brevo documents full pixel removal as Enterprise-only, and that flag does not control click tracking. Per-contact controls depend on account settings. Before enabling recovery for users, verify on an approved synthetic account that the delivered link goes directly to the V2 reset page with its fragment intact and that the account applies the intended tracking settings. [Brevo send API](https://developers.brevo.com/docs/send-a-transactional-email) · [Per-contact tracking](https://help.brevo.com/hc/en-us/articles/37113920427922-About-email-tracking-pixels-and-the-CNIL-recommendation-in-Brevo) · [Pixel removal](https://developers.brevo.com/changelog?rl_entry=b0194b76e6fd)
