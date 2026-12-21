# Contribute your journey

RailAI works without contributions. The journal is a separate, optional feature under the journey view. It never starts GPS on its own. The live provider, the personal speedometer and the research journal are independent.

## Passenger controls

1. Search for a running train and check its number and origin date. A sample or saved trip cannot start a journal.
2. Expand **Contribute your journey**. Choose whether to include completed station halts from the onboard tracker. Sharing requires a second, unchecked choice and is only offered on configured servers.
3. Choose **Start journal**. Select the station and record an observed arrival platform, departure platform, station display, announcement, changed platform or delay in whole minutes. A negative delay means an early arrival. Names, booking references, phone numbers and free text are unnecessary.
4. Use **Pause** to suspend journal entries and new uploads. Use **Stop** to end the session. An upload already in flight may still complete. The separate onboard tracker has its own stop control. Changing trains, closing or reloading the page, or reaching 24 hours ends recording. Pending reports stay on the device after the session ends.
5. **Export** saves a personal JSON copy without sharing credentials. **Delete** withdraws the journal and its server reports. Offline deletion replaces the local reports with a pending deletion receipt. Reopen the tracker online using the same browser and domain to retry. Keep this receipt until removal is acknowledged. Clearing browser storage first discards the ability to withdraw early. Exported copies must be removed separately.

A journal describes travel and can be sensitive. Avoid shared devices. Browser storage is local and unencrypted. Journal content and the withdrawal receipt expire seven days from the start, with cleanup on subsequent access. A shared session retains its train number, origin date, eligible halt codes, consent flags, anonymous random session digest, timestamps, station and typed observations. A station halt includes the estimated start time, elapsed seconds and classification. No track coordinates, device identifiers, cell tower numbers or movement streams enter this module. Hosting providers can process normal request metadata such as IP addresses under their own policies.

## Configuration and boundaries

Sharing defaults to **off**. Vercel's temporary filesystem always disables sharing. On one persistent host the built-in SQLite store suffices for local testing. On multiple workers or Vercel configure a dedicated secure PostgreSQL connection with `RAILAI_DATABASE_URL`. Review privacy obligations, configure backup retention and limit requests at the hosting layer before enabling public intake. Set `RAILAI_RESEARCH_ENABLED=1` on the server only after that review. Switching intake off does not prevent withdrawals against the same durable store. Keep that database reachable for the retention period when moving hosts.

For the [administrator dashboard](https://railai-sentinel-x.vercel.app/admin.html), set a separate, randomly generated server secret of at least 32 characters in `RAILAI_ADMIN_TOKEN`. A secrets manager can generate and store this for the administrator. Never use the RailRadar key, place credentials in a URL or commit them. Dashboard authentication is bearer-based and requires HTTPS outside local testing. Rotate the secret if exposed. Configure ingress rate limits and access restrictions for the admin API. The browser sends the operator credential only for the metrics request, clears the input and does not write the credential to local storage. The static shell contains no records.

The session token is generated on the device using 32 random bytes. Its holder can submit observations and withdraw the associated reports. The database stores its digest. This capability is separate from the administrator token. Each shared session must be bound to a recently fetched real-time run in the provider cache. Refresh the trip if it has expired. Starting a shared session requires a connection. During that session, offline reports queue locally. RailAI retries on connection recovery, manual retry and resume. It never silently starts a new sharing session after a reload.

## API and data quality

All paths are relative to `/api/v7/research`. OpenAPI documents field types, enums and bounds at `/docs`.

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/config` | Whether the operator permits sync, retention and session duration |
| POST | `/start` | Bind a journey bearer token to the selected train and date with explicit consent |
| POST | `/report` | Validate a batch of 1–20 observations, suppress duplicates and acknowledge receipt |
| DELETE | `/withdraw` | Remove all reports for this token and block retries using a short-lived revocation receipt |
| GET | `/admin` | Restricted aggregate counts and live forecast error totals |

The intake accepts up to 60 session starts per rolling hour across the store and 120 observations per session. Only eligible station codes are accepted. Start and observation times are checked against the 24-hour session and a 24-hour sync window. Invalid batches are rejected together. Matching reports from one session within two minutes are counted once. Completed automatic halt reports require separate permission. Delays are bounded from −60 to 600 minutes. Supported platform identifiers include 1, 2A and A1. Unsupported formats are rejected.

The dashboard groups observations by train, origin date, station and type. Arrival and departure platforms remain distinct. Other platform evidence is grouped by source and five-minute window. Halt starts and delays use five-minute windows. The latest vote per session is counted. Multiple sessions agree when platforms match, delay values span at most five minutes or halt durations span at most sixty seconds. A session count does not prove independent passengers. Window boundaries, repeated station codes, untrustworthy client clocks and multiple submissions from one passenger limit this method. The incoming segment statistic follows the eligible stop order.

All claims remain **unverified**. The dashboard separates agreeing groups, conflicting groups and single-session reports. No report changes a public platform assignment, force-updates a live ETA or supplies an automatic training label. External verification, durable review workflows, independent sensor evidence, operational drift monitoring and automatic promotion of retrained models remain future work. The standalone administration summary shows retained, accepted journal data. It does not log invalid payloads or provide lifetime submission counts.

Run `python -m pytest tests/test_research.py` for store, authorization, validation, deduplication, matching, expiry and withdrawal checks. Use a local test store and sample fixtures for development.
