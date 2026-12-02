# Sugar Bliss: Supabase setup

This project uses Supabase Auth for customer and shopkeeper accounts. The shopkeeper role is assigned only to the email configured on the server. Customer sign-up cannot grant shopkeeper access. For local development, app records use SQLite. For an app shared over the internet, set `DATABASE_URL` to the Supabase Postgres session-pooler connection string so all devices use one database.

## 1. Create a Supabase project

1. Create a project at [supabase.com/dashboard](https://supabase.com/dashboard).
2. Save the database password you choose in a password manager. It is separate from customer/shopkeeper passwords and is used only in the server-side Postgres connection string for cloud hosting.
3. Wait for the project to finish provisioning.

## 2. Configure email authentication

In the Supabase dashboard:

1. Open **Authentication → Providers → Email** and enable email/password sign-in.
2. Keep email confirmation enabled for a real deployment. Customers will need to confirm their email before signing in.
3. Open **Authentication → URL Configuration**:
   - Set **Site URL** to `http://127.0.0.1:8000` for local development.
   - Add `http://127.0.0.1:8000/**` and `http://localhost:8000/**` to the allowed redirect URLs.

For production, replace the local URLs with the HTTPS domain where Sugar Bliss will run. Configure SMTP in Supabase before relying on confirmation emails for real customers.

## 3. Get the project URL and publishable key

Open the project's **Connect** dialog or **Project Settings → API Keys** and copy:

- The **Project URL**
- The **Publishable key** (usually starts with `sb_publishable_`)

This app only needs the publishable key for its Supabase Auth requests. Do not put a Supabase secret/service-role key in the website or send one in chat. See [Supabase API keys](https://supabase.com/docs/guides/getting-started/api-keys).

## 4. Set the local environment

In PowerShell, from the project directory:

```powershell
Copy-Item .env.example .env
```

Open `.env` and replace the example values:

```dotenv
SUPABASE_URL=https://your-real-project-ref.supabase.co
SUPABASE_PUBLISHABLE_KEY=sb_publishable_your_real_key
DATABASE_URL=
SUGAR_BLISS_SHOPKEEPER_EMAIL=the-shopkeeper-email@example.com
SUGAR_BLISS_COOKIE_SECURE=0
```

Use the exact same shopkeeper email in Supabase and in `SUGAR_BLISS_SHOPKEEPER_EMAIL`. `.env` is ignored by Git; do not commit it.

## 5. Create the shopkeeper account

Create the shopkeeper user from **Supabase Dashboard → Authentication → Users → Add user**. Set its email to the configured shopkeeper email and choose a strong password. Do not create the shopkeeper account through the public customer registration form.

The backend checks this configured email when assigning the `shopkeeper` role. Every other Supabase Auth account is treated as a customer.

## 6. Install and run Sugar Bliss

```powershell
py -m pip install -r requirements.txt
py -m uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

Open:

- Customer page on this computer: `http://127.0.0.1:8000/customer.html`
- Shopkeeper page on this computer: `http://127.0.0.1:8000/shopkeeper.html`

Keep this terminal open while using the app. Do not use VS Code Live Server on port 5500; it cannot handle the backend API requests.

Customer registration and sign-in use Supabase Auth. If email confirmation is enabled, create and confirm a customer account on the computer first, then sign in on the phone.

## Local customer and shopkeeper preview without sign-in

For a quick local preview of both pages, set this environment variable before starting the server:

```powershell
$env:SUGAR_BLISS_LOCAL_TEST_MODE = "1"
py -m uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Open both pages from this same server: `http://127.0.0.1:8000/customer.html` and `http://127.0.0.1:8000/shopkeeper.html`. Orders placed in the customer page will appear in the shopkeeper desk because both pages use the same backend and database. In this mode, sign-in is skipped for both roles and test access is accepted only from the local computer. To restore normal authentication, stop the server, run `$env:SUGAR_BLISS_LOCAL_TEST_MODE = "0"` (or open a fresh PowerShell window), and restart it.

**Never enable local test mode on a public or LAN-accessible deployment.** The server checks for a loopback client and hostname as an extra guard, but this preview is not a production authentication mechanism. For production or phone access, use the normal Supabase sign-in flow.

## Shopkeeper ingredient stock

The shopkeeper desk lists ingredients used by the prep recipes. Solid stock is tracked in kilograms and liquid stock in liters; new ingredients start at 0. When an order is received, the app automatically deducts its recipe quantities from stock. If stock is insufficient, it can become negative and the desk shows the shortage; update the stock entry when ingredients are replenished. Each order is deducted only once. Existing stock quantities are converted to kg/L when the app starts. Older received orders that predate automatic deduction are deducted when first moved to **Preparing**. Frying oil quantities are estimates, and recipe items without a specified quantity are not deducted automatically.

The shopkeeper desk checks for new orders every five seconds and plays an in-page alert. To receive desktop/browser notifications while the desk is open, click **Enable order alerts** in the shopkeeper page header and allow notifications in the browser prompt.

## 7. Open the customer page on a phone on the same Wi-Fi

1. Keep the computer and phone connected to the same private Wi-Fi network.
2. On the computer, run `ipconfig` and find the Wi-Fi adapter's **IPv4 Address** (for example, `192.168.1.25`).
3. On the phone, open `http://YOUR-COMPUTER-IP:8000/customer.html`, replacing the example with that IPv4 address.
4. Sign in with a customer account and place a small test order. Keep the backend terminal running.
5. On the computer, open `http://127.0.0.1:8000/shopkeeper.html` and sign in with the shopkeeper account. New orders should appear within about five seconds.

If Windows asks whether Python can communicate on a network, allow it only on your private/home network. If the phone cannot connect, check that both devices are on the same Wi-Fi and that the computer's firewall allows the app on a private network.

When `DATABASE_URL` is blank, the app stores orders, sales, and shop settings in `sugar_bliss.sqlite3` on the computer running the backend. This is local development storage. It is not shared with the cloud database.

Customers can choose cash at pickup, UPI online, or card online. Online payment reporting is manual: the shopkeeper must verify the payment in the desk and mark it paid. No payment gateway or merchant payment details are configured, so the app does not collect card or UPI payments itself.

## Hosting notes

To use the app on different Wi-Fi networks and devices, deploy the FastAPI app as a public HTTPS web service and use Supabase Postgres as its shared database. This project includes a `render.yaml` deployment template.

1. Push the project to a **private Git repository**. Confirm `.env`, `.venv`, and `sugar_bliss.sqlite3` are not included. Never commit passwords, database URLs, or API keys.
2. In Supabase Dashboard → **Connect**, choose **Session pooler** and copy its connection string. Supabase documents the session pooler for persistent backends on IPv4 networks. Keep this string private.
3. In your hosting dashboard, create a web service from the repository using `render.yaml`.
4. Add these values in the host's environment settings: `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `DATABASE_URL`, and `SUGAR_BLISS_SHOPKEEPER_EMAIL`. Set `SUGAR_BLISS_COOKIE_SECURE=1` and `SUGAR_BLISS_LOCAL_TEST_MODE=0`.
5. After the host gives you its HTTPS address, set Supabase Auth → **URL Configuration → Site URL** to that address and add the address to allowed redirect URLs. Supabase uses the Site URL for email confirmation links when the app does not provide a separate redirect.
6. Open both pages at the hosted address: `/customer.html` and `/shopkeeper.html`. Customers and the shopkeeper can use them from any Wi-Fi. The shopkeeper page refreshes its order data automatically.

When `DATABASE_URL` is set, the app creates its tables in Supabase Postgres on startup and enables row-level security on those tables. The browser never receives the database connection string. Supabase Auth still handles account sign-in.

The included Render template uses a free web service, which may sleep after inactivity; the first visit after sleeping can take longer. For a shop that needs the order page ready at all times, choose an always-on web-service plan. Check the host's current plan limits before deployment.

Existing orders in a local `sugar_bliss.sqlite3` file are not automatically copied to the hosted database. Back up that file before changing storage.
