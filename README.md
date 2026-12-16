# YouTube Animation Trend Bot

Read-only analytics bot for channel UCSr8FlySD-RXXvJy3O5bn4A. It detects likely animation uploads from title, description and tags, then ranks the top three using the last seven complete days of channel analytics.

## Features

- Reads uploads from the authenticated channel.
- Detects animation-related videos using configurable keywords in bot.py.
- Uses YouTube Analytics views, likes and comments for a seven-day window.
- Generates Markdown and JSON reports.
- Supports local terminal approval to prepare a Community-post draft.
- Runs daily at 09:00 India Standard Time (03:30 UTC).

The score is a heuristic based on recent views plus a capped engagement-rate bonus. It is not YouTube's official trending score. Keyword detection can miss videos whose metadata does not mention animation.

## Google Cloud and OAuth setup

1. Create/select a Google Cloud project.
2. Enable YouTube Data API v3 and YouTube Analytics API.
3. Configure the OAuth consent screen.
4. Create an OAuth Client ID of type Desktop app and download its JSON.
5. Save it locally as client_secret.json in the repository folder.

Use the Google account that owns or has access to the target channel. The bot verifies the authenticated channel ID before retrieving analytics.

## Local run

Use Python 3.10 or later.

~~~bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python auth_setup.py
python bot.py --mode report
~~~

The OAuth flow creates token.json. Keep client_secret.json and token.json private; both are ignored by Git.

## Terminal approval

After generating the report locally:

~~~bash
python bot.py --mode approve
~~~

Choose one of the top three. The bot writes output/approved_video.json and output/approved_post.md. Review the draft and publish it manually in YouTube Studio.

No other creators' videos are downloaded, copied or re-uploaded. No Community post is published automatically.

## GitHub Actions setup

Open repository Settings → Secrets and variables → Actions → New repository secret. Add:

- YOUTUBE_CLIENT_SECRET_JSON: complete contents of client_secret.json.
- YOUTUBE_TOKEN_JSON: complete contents of the locally generated token.json.

Then open Actions → YouTube Animation Trend Report and run it manually once. Scheduled runs occur daily at 09:00 IST. GitHub scheduled jobs can start later than the exact cron time.

The workflow uploads daily_report.md and daily_report.json as an artifact for 30 days. It cannot prompt for terminal approval; use --mode approve locally.

## OAuth maintenance

The workflow refreshes expired access tokens when a refresh token is available. If Google revokes the refresh token or authentication fails, run python auth_setup.py again locally and replace the YOUTUBE_TOKEN_JSON secret.

Do not commit tokens, client secrets or API keys.

## Project files

- bot.py — analytics, animation detection, ranking and local approval.
- auth_setup.py — local OAuth bootstrap.
- .github/workflows/youtube-trendbot.yml — daily report workflow.
- requirements.txt — Python dependencies.
