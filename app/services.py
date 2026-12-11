"""Bekannte Dienste: Erkennung am Link, Login-Cookies, bevorzugtes Werkzeug.

Die gleiche Liste gibt es im Browser (GET /api/services), damit Erkennung und Konten-Seite
ueberall gleich sind. Andere Links funktionieren trotzdem (Dienst "web").
"""
import re
from urllib.parse import urlparse

SERVICES = {
    "instagram": {"label": "Instagram", "domains": ["instagram.com", "instagr.am"],
                  "login_cookies": ["sessionid"], "fields": ["sessionid"],
                  "login_url": "https://www.instagram.com/accounts/login/", "first": "gallery-dl",
                  "single": r"/(p|reel|reels|tv|stories)/", "needs_login": True},
    "facebook": {"label": "Facebook", "domains": ["facebook.com", "fb.watch", "fb.com"],
                 "login_cookies": ["c_user"], "fields": ["c_user", "xs"],
                 "login_url": "https://www.facebook.com/login/", "first": "yt-dlp", "single": None, "needs_login": True},
    "x": {"label": "X / Twitter", "domains": ["x.com", "twitter.com", "fxtwitter.com", "vxtwitter.com"],
          "login_cookies": ["auth_token"], "fields": ["auth_token", "ct0"],
          "login_url": "https://x.com/i/flow/login", "first": "gallery-dl", "single": r"/status/", "needs_login": True},
    "tiktok": {"label": "TikTok", "domains": ["tiktok.com"], "login_cookies": ["sessionid"], "fields": ["sessionid"],
               "login_url": "https://www.tiktok.com/login", "first": "yt-dlp",
               "single": r"/(video|photo|t)/|^(vm|vt)\.tiktok", "needs_login": False},
    "youtube": {"label": "YouTube", "domains": ["youtube.com", "youtu.be", "youtube-nocookie.com"],
                "login_cookies": ["SAPISID", "__Secure-3PAPISID"], "fields": [],
                "login_url": "https://accounts.google.com/ServiceLogin?service=youtube", "first": "yt-dlp",
                "single": r"watch|youtu\.be|/shorts/|/live/|/embed/", "needs_login": False},
    "reddit": {"label": "Reddit", "domains": ["reddit.com", "redd.it"], "login_cookies": ["reddit_session", "token_v2"],
               "fields": ["reddit_session"], "login_url": "https://www.reddit.com/login/", "first": "gallery-dl",
               "single": r"/comments/|/s/|redd\.it", "needs_login": False},
    "threads": {"label": "Threads", "domains": ["threads.net", "threads.com"], "login_cookies": ["sessionid"],
                "fields": ["sessionid"], "login_url": "https://www.threads.com/login", "first": "gallery-dl",
                "single": r"/post/", "needs_login": True},
    "pinterest": {"label": "Pinterest", "domains": ["pinterest.com", "pinterest.de", "pin.it"],
                  "login_cookies": ["_pinterest_sess"], "fields": [], "login_url": "https://www.pinterest.de/login/",
                  "first": "gallery-dl", "single": r"/pin/|pin\.it", "needs_login": False},
    "vimeo": {"label": "Vimeo", "domains": ["vimeo.com"], "login_cookies": ["vimeo"], "fields": [],
              "login_url": "https://vimeo.com/log_in", "first": "yt-dlp", "single": r"/\d+", "needs_login": False},
}


def detect(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    for sid, s in SERVICES.items():
        if any(host == d or host.endswith("." + d) for d in s["domains"]):
            return sid
    return "web"


class NotASinglePost(ValueError):
    pass


def check_single(url: str, sid: str) -> None:
    """Verhindert, dass ein Profil- oder Kanal-Link versehentlich komplett geladen wird."""
    s = SERVICES.get(sid)
    if not s or not s["single"]:
        return
    u = urlparse(url)
    if not re.search(s["single"], (u.hostname or "") + u.path, re.I):
        raise NotASinglePost(f"Das sieht nach einem {s['label']}-Profil oder -Kanal aus, nicht nach einem einzelnen Beitrag.")


def public() -> dict:
    return {k: {f: v[f] for f in ("label", "domains", "login_cookies", "fields", "login_url", "needs_login")}
            for k, v in SERVICES.items()}
