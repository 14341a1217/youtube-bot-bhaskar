import argparse
import json
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
CHANNEL_ID = os.getenv("YOUTUBE_CHANNEL_ID", "UCSr8FlySD-RXXvJy3O5bn4A")
OUTPUT_DIR = Path("output")
ANIMATION_TERMS = {
    "animation", "animated", "cartoon", "2d animation", "3d animation",
    "anime", "motion graphics", "cgi", "animated short", "animation short",
    "stop motion", "character animation",
}

def load_credentials():
    path = Path("token.json")
    if not path.exists():
        raise SystemExit("token.json missing. Run python auth_setup.py first.")
    creds = Credentials.from_authorized_user_file(str(path), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        path.write_text(creds.to_json(), encoding="utf-8")
    if not creds.valid:
        raise SystemExit("OAuth credentials invalid. Re-run python auth_setup.py and update the GitHub secret.")
    return creds

def verify_channel(youtube):
    response = youtube.channels().list(part="id,snippet,contentDetails", mine=True).execute()
    items = response.get("items", [])
    if not items:
        raise SystemExit("Authenticated Google account has no accessible YouTube channel.")
    channel = items[0]
    if CHANNEL_ID and channel["id"] != CHANNEL_ID:
        raise SystemExit(f"Channel mismatch: expected {CHANNEL_ID}, received {channel['id']}.")
    return channel

def fetch_uploads(youtube, playlist_id, limit=500):
    videos, page_token = [], None
    while len(videos) < limit:
        page = youtube.playlistItems().list(
            part="contentDetails", playlistId=playlist_id,
            maxResults=min(50, limit - len(videos)), pageToken=page_token
        ).execute()
        ids = [x.get("contentDetails", {}).get("videoId") for x in page.get("items", [])]
        ids = [x for x in ids if x]
        for offset in range(0, len(ids), 50):
            details = youtube.videos().list(
                part="snippet,statistics", id=",".join(ids[offset:offset + 50])
            ).execute()
            videos.extend(details.get("items", []))
        page_token = page.get("nextPageToken")
        if not page_token:
            break
    return videos

def is_animation(video):
    snippet = video.get("snippet", {})
    searchable = " ".join([
        snippet.get("title", ""), snippet.get("description", ""),
        " ".join(snippet.get("tags", []) or [])
    ]).lower()
    return any(term in searchable for term in ANIMATION_TERMS)

def fetch_analytics(analytics, start_date, end_date):
    rows, start_index = {}, 1
    while True:
        result = analytics.reports().query(
            ids=f"channel=={CHANNEL_ID}",
            startDate=start_date.isoformat(), endDate=end_date.isoformat(),
            metrics="views,likes,comments", dimensions="video",
            sort="-views", maxResults=200, startIndex=start_index
        ).execute()
        headers = [x["name"] for x in result.get("columnHeaders", [])]
        batch = result.get("rows", [])
        for row in batch:
            item = dict(zip(headers, row))
            rows[item["video"]] = {
                "views_7d": int(item.get("views", 0) or 0),
                "likes_7d": int(item.get("likes", 0) or 0),
                "comments_7d": int(item.get("comments", 0) or 0),
            }
        if len(batch) < 200:
            break
        start_index += len(batch)
    return rows

def rank_score(stats):
    views = stats["views_7d"]
    interactions = stats["likes_7d"] + stats["comments_7d"]
    engagement = interactions / views if views else 0.0
    score = views + views * min(engagement, 0.25) * 4
    return round(score, 2), round(engagement * 100, 2)

def make_report(channel, videos, analytics_rows, start_date, end_date):
    candidates = []
    for video in videos:
        if not is_animation(video):
            continue
        vid = video["id"]
        snippet = video.get("snippet", {})
        stats = analytics_rows.get(vid, {"views_7d": 0, "likes_7d": 0, "comments_7d": 0})
        score, engagement = rank_score(stats)
        candidates.append({
            "video_id": vid, "title": snippet.get("title", "Untitled"),
            "url": f"https://www.youtube.com/watch?v={vid}",
            "published_at": snippet.get("publishedAt"),
            **stats, "engagement_rate_percent": engagement, "trend_score": score
        })
    candidates.sort(key=lambda x: (x["trend_score"], x["views_7d"]), reverse=True)
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "channel_id": channel["id"], "channel_title": channel.get("snippet", {}).get("title"),
        "analytics_window": {"start": start_date.isoformat(), "end": end_date.isoformat()},
        "animation_candidates_found": len(candidates), "top_3": candidates[:3],
        "methodology": "Keyword-based animation detection; ranking uses recent views plus a capped engagement-rate bonus. This is a heuristic, not YouTube's official trending score."
    }

def write_report(report):
    OUTPUT_DIR.mkdir(exist_ok=True)
    (OUTPUT_DIR / "daily_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = [
        f"# Animation report — {report['channel_title'] or report['channel_id']}",
        f"Analytics window: {report['analytics_window']['start']} to {report['analytics_window']['end']}",
        f"Animation candidates found: {report['animation_candidates_found']}", ""
    ]
    if not report["top_3"]:
        lines.append("No animation videos matched the configured metadata keywords.")
    for number, item in enumerate(report["top_3"], 1):
        lines.extend([
            f"## {number}. {item['title']}", f"- Video: {item['url']}",
            f"- Views (7 days): {item['views_7d']}",
            f"- Likes / comments: {item['likes_7d']} / {item['comments_7d']}",
            f"- Engagement rate: {item['engagement_rate_percent']}%",
            f"- Trend score: {item['trend_score']}", ""
        ])
    lines.extend(["---", report["methodology"]])
    (OUTPUT_DIR / "daily_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

def approve():
    path = OUTPUT_DIR / "daily_report.json"
    if not path.exists():
        raise SystemExit("No report found. Run python bot.py --mode report first.")
    candidates = json.loads(path.read_text(encoding="utf-8")).get("top_3", [])
    if not candidates:
        raise SystemExit("No ranked animation videos available.")
    for i, item in enumerate(candidates, 1):
        print(f"{i}. {item['title']} — {item['views_7d']} views / 7d")
        print(f"   {item['url']}")
    choice = input("Choose 1-3 to prepare a Community post draft, or q to quit: ").strip().lower()
    if choice == "q":
        return
    if not choice.isdigit() or not 1 <= int(choice) <= len(candidates):
        raise SystemExit("Invalid selection.")
    selected = candidates[int(choice) - 1]
    draft = (
        f"✨ Animation pick of the day!\n\n{selected['title']}\n"
        f"Watch here: {selected['url']}\n\n"
        "What was your favorite moment? Tell us in the comments!\n\n"
        "#Animation #AnimatedShorts"
    )
    (OUTPUT_DIR / "approved_video.json").write_text(json.dumps(selected, indent=2), encoding="utf-8")
    (OUTPUT_DIR / "approved_post.md").write_text(draft + "\n", encoding="utf-8")
    print("Draft saved to output/approved_post.md. Review and publish manually in YouTube Studio.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["report", "approve"], default="report")
    args = parser.parse_args()
    if args.mode == "approve":
        approve()
        return
    credentials = load_credentials()
    youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    analytics = build("youtubeAnalytics", "v2", credentials=credentials, cache_discovery=False)
    channel = verify_channel(youtube)
    uploads_id = channel["contentDetails"]["relatedPlaylists"]["uploads"]
    videos = fetch_uploads(youtube, uploads_id)
    # Analytics reporting is delayed; use the last seven complete days.
    end_date = date.today() - timedelta(days=1)
    start_date = end_date - timedelta(days=6)
    rows = fetch_analytics(analytics, start_date, end_date)
    report = make_report(channel, videos, rows, start_date, end_date)
    write_report(report)
    print(f"Report created in output/. Ranked videos: {len(report['top_3'])}")

if __name__ == "__main__":
    main()
