# Hosting the Stripe webhook

Run the webhook on a server so tax is added to Stripe invoices all the time,
without your computer or `stripe listen`. This guide uses
[Vercel](https://vercel.com): its free Hobby plan needs no card, and it runs
`api/vercel_handler.py` on each request (`pyproject.toml` tells it where), so
there is no server to keep awake. Any host that runs Python also works
(`python stripe_tax_webhook.py` with `HOST=0.0.0.0` and `PORT` set).

## 1. Deploy on Vercel

1. Sign up at vercel.com with **Continue with GitHub** and pick the free **Hobby** plan.
2. **Add New > Project**, import the Tax-Engine repository. Framework preset: **Other**.
   Leave the build settings empty.
3. Open **Environment Variables** and add:
   - `STRIPE_SECRET_KEY`: your `sk_test_...` key
   - `STRIPE_WEBHOOK_SECRET`: `whsec_later` for now; you get the real one in step 2
   - `TAXENGINE_COLLECT_IN`: `WA`
   - Optional, for businesses that install the app: `SUPABASE_URL`,
     `SUPABASE_SERVICE_ROLE_KEY` and `STRIPE_CONNECT_WEBHOOK_SECRET` (see `docs/supabase.md`),
     and `STRIPE_APP_SECRET` (see `docs/stripe-app.md`)
4. Click **Deploy**. Vercel shows the address, for example `https://tax-engine-abc.vercel.app`.
   Open it in a browser: it should say `tax engine webhook: ok`. If it says
   `not configured`, a variable is missing or misspelled.

## 2. Tell Stripe where to send events

1. In the Stripe Dashboard, in the same sandbox or test mode as your key, go to
   **Developers > Webhooks > Add destination**.
2. Pick these events: `invoice.created`, `invoice.updated`, `invoiceitem.created`,
   `invoiceitem.deleted`, `customer.updated`.
3. Destination: webhook endpoint, URL `https://<your-vercel-address>/webhook`.
4. Create it, then reveal its **signing secret** (`whsec_...`).
5. In Vercel, go to **Settings > Environment Variables**, set `STRIPE_WEBHOOK_SECRET`
   to that secret, then **Deployments > ... > Redeploy**. Vercel only picks up a
   changed variable on a new deploy.

## 3. Try it

Stop `stripe listen` and `python stripe_tax_webhook.py` on your computer, then create or
edit a draft invoice for a Washington customer in the Dashboard. The tax appears
within a few seconds. Vercel's **Logs** tab shows a line per event, such as
`in_...: tax 6.39 (invoice.updated)`. Stripe's webhook page shows each delivery and
its response.

## Notes

- Vercel's Hobby plan is for personal, non-commercial use. Before billing real
  customers, move to a paid plan.
- Live mode is off until you add a live key (see "Going live" below). Until then,
  live events are answered but ignored, so nothing real is touched.
- Washington rates come from DOR's address lookup service, and location names from
  `taxengine/states/washington/dor-files/Rates_26Q4.csv`. Replace that file each quarter (the next one is due
  for January 1).
- Free trial: every business gets 90 days free from its first install. Nobody is
  cut off when it ends until `TAXENGINE_TRIAL_CUTOFF=1` is set (see "Free trial"
  in `docs/supabase.md`).
- For the monthly report, run `python monthly_tax_report.py 2026-11` on your computer. It
  reads the invoices from Stripe and needs nothing from the server.

## Going live

The code is ready for live mode; it stays off until these variables are set. One
deployment serves both modes: each Stripe event says whether it is live, and the
server uses the matching key.

Before you start: the Stripe account must be activated (a registered business and
bank account), and Vercel must be on a paid plan (Hobby is non-commercial only).

1. In the Stripe Dashboard, switch to **live mode** and create a restricted key
   (**Developers > API keys > Create restricted key**) with write access to
   invoices and credit notes and read access to products. Never paste it into a
   chat or a screenshot; it goes only into Vercel.
2. In live mode, add the same webhook destinations as in test mode:
   - the Connect endpoint (events from businesses that installed the app):
     `invoice.created`, `invoice.updated`, `invoiceitem.created`, `invoiceitem.deleted`
     and the app install events, URL `https://<your-vercel-address>/webhook`;
   - optionally the platform's own endpoint, with the invoice events.
3. In Vercel, add:
   - `STRIPE_LIVE_SECRET_KEY`: the restricted key (`rk_live_...`) or `sk_live_...`
   - `STRIPE_LIVE_CONNECT_WEBHOOK_SECRET`: the live Connect endpoint's signing secret
   - `STRIPE_LIVE_WEBHOOK_SECRET`: the live platform endpoint's secret, if you made one
   Then **Redeploy**. The address now says `tax engine webhook: ok (live mode on)`.
4. Upload the app to the live account and publish it (see `docs/stripe-app.md`).

To turn live mode off again, remove `STRIPE_LIVE_SECRET_KEY` and redeploy. The
server refuses a live key in `STRIPE_SECRET_KEY` or a test key in
`STRIPE_LIVE_SECRET_KEY`, so the two can't be swapped by mistake.
