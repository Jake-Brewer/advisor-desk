# Real connectors: Salesforce and Snowflake

Same tools, same hook, same skills. Only the place the data comes from changes. Both accounts are free,
and the data you put in them is made up. Settings are saved in `~/.config/advisor-desk/`, never in the repo.

Status: run live on 2026-12-11 against a Developer Edition org and a Snowflake trial account. Not run
against a production tenant.

## Salesforce (Developer Edition, about 20 minutes)

1. Sign up at <https://developer.salesforce.com/signup>, then confirm by email and set your password.
2. Setup, search **External Client App Manager**, **New External Client App**.
   - Name: `Advisor Desk practice`. Distribution: Local.
   - Enable OAuth. Callback URL: `http://localhost:1717/callback`
   - Scopes: *Manage user data via APIs (api)* and *Perform requests at any time (refresh_token)*.
   - Require PKCE: **on**. Require secret for Web Server Flow and for Refresh Token Flow: **off**.
   - A new org may also force **refresh token rotation** and expire a token left idle for 30 days. The
     connector saves each new token; after a long break, run step 4 again.
3. Open the app's OAuth settings and copy the **Consumer Key** (an id, not a secret). Wait a few minutes.
4. `python3 connect/salesforce_login.py CONSUMER_KEY --login-url https://YOURDOMAIN.develop.my.salesforce.com`
5. `python3 connect/salesforce_seed.py` adds the two practice households.
6. `./start.sh --salesforce`, then ask: *Prepare me for my call with Dana Sample.*

**Limit:** read-only is enforced here by the connector, not by Salesforce. You signed in as the
admin, so the token itself could write. In production the sign-in is a user whose permission set can only read.

## Snowflake (30-day trial, no card, about 15 minutes)

1. Sign up at <https://signup.snowflake.com> on the **AI Data Cloud** tab. The developer (CoCo) trial
   can ask for a card.
2. Find your account identifier in the account menu, bottom left. Write it as `ORGNAME-ACCOUNTNAME`.
3. `python3 connect/snowflake_setup.py ORGNAME-ACCOUNTNAME` makes a key pair and prints SQL.
4. Paste the SQL into a Snowflake worksheet and run all of it.
5. `python3 connect/snowflake_check.py` should read the rows, then show Snowflake **refusing** a delete.
6. `./start.sh --snowflake` (or `--salesforce --snowflake` for both).

**How access is limited:** a service user with a key pair, no password, and a role that can read one table. Here the
database refuses the write, whatever the model or the code tries.

## How the two compare

| Question                 | Salesforce                           | Snowflake                                   |
|--------------------------|--------------------------------------|---------------------------------------------|
| Who signs in             | A person, in the browser (OAuth)     | A service user (key pair)                   |
| Secret kept              | Refresh token, mode 600              | Private key, mode 600                       |
| Read-only enforced by    | The connector                        | Snowflake's role grants                     |
| Injection stopped by     | Escaping and record-id check         | Bound parameters                            |
