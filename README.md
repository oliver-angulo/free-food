# Vandy Free Food

Finds every Vanderbilt event with free food in the next week and emails a daily digest to subscribers.

Live site: https://vandy-free-food.vercel.app (Vercel deploys `docs/` on every push to main)

## How it works

1. **Fetch.** Pulls approved events from [AnchorLink](https://anchorlink.vanderbilt.edu/events) using the same public JSON endpoint the events page uses. No login and no HTML scraping. Requests are paged one at a time with a 1 second pause.
2. **Detect.** Each event gets a confidence level:
   - **confirmed**: the host ticked AnchorLink's *Free Food* perk
   - **likely**: a strong phrase such as "pizza will be provided", "free food", "enjoy Chick-fil-A", or a food word in the event name ("Midnight Breakfast")
   - **maybe**: a food word with nothing else around it ("coffee and snacks")

   Phrases like *bake sale*, *tickets*, a dollar price, *brown bag* or *bring your dinner* cancel keyword matches. Events longer than 36 hours are skipped.
3. **Digest.** Groups events by day in Central time, with the quote that triggered each match.

In a test week (Dec 6 to 12, 2026) AnchorLink had 170 events, 31 tagged Free Food, and about a dozen more with food that only the keyword pass caught.

## Scheduling

GitHub's own cron often runs hours late on small repos, so Supabase starts the jobs:

- `pg_cron` calls the `subs` edge function during the 7 AM Central hour, which starts `daily.yml` through GitHub's API. A `digest_runs` row per day makes sure the digest goes out once.
- A signup starts `confirmations.yml` right away, so the confirm email arrives in about a minute.
- The GitHub cron lines stay as a backup.

Needs a fine-grained GitHub token (Actions: read and write, this repo only) saved as the `GITHUB_TOKEN` edge function secret in Supabase.

## Run it

```bash
pip install -r requirements-dev.txt
python -m freefood                 # this week's list
python -m freefood --days 3 --no-maybe --html digest.html
pytest -q                          # tests
```

## Roadmap

- [x] Phase 1: AnchorLink fetcher + free food detector
- [x] Phase 2: daily 7 AM Central email (GitHub Actions + Gmail), needs secrets GMAIL_ADDRESS, GMAIL_APP_PASSWORD, DIGEST_TO
- [ ] Phase 3: website with today's list, subscribe and unsubscribe
- [ ] Phase 4: more sources (MyVU Events, department seminars)
- [ ] Phase 5: smarter matching, same-day alerts, calendar feed

A student project, not an official Vanderbilt service.
