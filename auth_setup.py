from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]

def main():
    client_file = Path("client_secret.json")
    if not client_file.exists():
        raise SystemExit("Download a Google OAuth Desktop App client JSON and save it as client_secret.json.")
    flow = InstalledAppFlow.from_client_secrets_file(str(client_file), SCOPES)
    credentials = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    Path("token.json").write_text(credentials.to_json(), encoding="utf-8")
    print("Created token.json. Keep it private; never commit it.")

if __name__ == "__main__":
    main()
