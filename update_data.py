#!/usr/bin/env python3
"""
Collecte automatique des données publiques pour Quotidien (GitHub Pages).
Aucune donnée personnelle n'est lue ni stockée ici.
Utilise uniquement la bibliothèque standard Python (aucune dépendance pip).
"""
import json
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Zurich")
NOW = datetime.now(TZ)
YESTERDAY = NOW - timedelta(days=1)
YMD_ESPN = YESTERDAY.strftime("%Y%m%d")
Y_LABEL = YESTERDAY.strftime("%d.%m.%Y")
NOW_LABEL = NOW.strftime("%d.%m.%Y %H:%M")

# Coordonnées des stations Magic Pass / VD & VS
SKI_COORDS = [
    ("villars", 46.298, 7.058),
    ("glacier3000", 46.353, 7.204),
    ("leysin", 46.342, 7.011),
    ("mosses", 46.398, 7.101),
    ("rochersdenaye", 46.432, 6.976),
    ("stcergue", 46.453, 6.161),
    ("ladole", 46.425, 6.099),
    ("rasses", 46.835, 6.535),
    ("valleedejoux", 46.631, 6.306),
    ("anzere", 46.298, 7.400),
    ("belalp", 46.373, 7.988),
    ("eischoll", 46.290, 7.775),
    ("dentblanche", 46.026, 7.482),
    ("grimentz", 46.179, 7.575),
    ("gspon", 46.224, 7.893),
    ("jeizinen", 46.322, 7.721),
    ("lauchernalp", 46.405, 7.774),
    ("marecottes", 46.110, 7.001),
    ("leukerbad", 46.380, 7.629),
    ("mayens", 46.265, 7.285),
    ("moosalp", 46.251, 7.834),
    ("nax", 46.226, 7.429),
    ("ovronnaz", 46.205, 7.167),
    ("rosswald", 46.302, 8.037),
    ("saasalmagell", 46.093, 7.957),
    ("saasfee", 46.109, 7.929),
    ("stluc", 46.221, 7.603),
    ("unterbaech", 46.278, 7.785),
    ("vercorin", 46.253, 7.530),
    ("visperterminen", 46.257, 7.901),
    ("crans", 46.310, 7.479),
]

def fetch_json(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "QuotidienBot/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

def fetch_rss_items(url, limit=5, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "QuotidienBot/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)
    items = []
    for item in root.findall(".//item")[:limit]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        pub_short = pub[5:16] if len(pub) >= 16 else ""
        if title:
            if link:
                html = f'<a href="{link}" target="_blank" rel="noopener" style="color:inherit;text-decoration:none;"><strong>{title}</strong></a>'
                if pub_short:
                    html += f' <span class="muted">({pub_short})</span>'
                items.append(html)
            else:
                items.append(title)
    return items

def map_wmo_code(c):
    if c is None:
        return "Inconnu"
    if c <= 1:
        return "Dégagé"
    if c <= 3:
        return "Nuageux"
    if c >= 71:
        return "Neige"
    return "Pluie/Averses"

def get_weather():
    url = (
        "https://api.open-meteo.com/v1/forecast"
        "?latitude=46.64,46.52,46.95&longitude=6.63,6.63,7.45"
        "&current=temperature_2m,weather_code"
        "&daily=temperature_2m_max,temperature_2m_min"
        "&timezone=Europe%2FZurich"
    )
    data = fetch_json(url)
    if isinstance(data, list) and len(data) >= 3:
        t_min = round(min(data[0]["daily"]["temperature_2m_min"]))
        t_max = round(max(data[0]["daily"]["temperature_2m_max"]))
        return {
            "source": "Open-Meteo (GitHub)",
            "echallens": {
                "temp": round(data[0]["current"]["temperature_2m"]),
                "desc": map_wmo_code(data[0]["current"]["weather_code"]),
            },
            "lausanne": {
                "temp": round(data[1]["current"]["temperature_2m"]),
                "desc": map_wmo_code(data[1]["current"]["weather_code"]),
            },
            "suisse": {
                "temp": round(data[2]["current"]["temperature_2m"]),
                "desc": map_wmo_code(data[2]["current"]["weather_code"]),
            },
            "week": f"Prévision 7 jours (Echallens) : min {t_min}°C / max {t_max}°C (Open-Meteo).",
        }
    return None

def get_pollen():
    url = (
        "https://air-quality-api.open-meteo.com/v1/air-quality"
        "?latitude=46.64&longitude=6.63"
        "&current=alder_pollen,birch_pollen,grass_pollen,mugwort_pollen,ragweed_pollen"
    )
    cur = fetch_json(url).get("current", {})
    raw = [
        ("Aulne", cur.get("alder_pollen") or 0),
        ("Bouleau", cur.get("birch_pollen") or 0),
        ("Graminées", cur.get("grass_pollen") or 0),
        ("Armoise", cur.get("mugwort_pollen") or 0),
        ("Ambroisie", cur.get("ragweed_pollen") or 0),
    ]
    items = [{"name": name, "val": val} for name, val in raw if val > 0]
    return {"season": len(items) > 0, "items": items}

def get_ski_temps():
    lats = ",".join(str(c[1]) for c in SKI_COORDS)
    lons = ",".join(str(c[2]) for c in SKI_COORDS)
    url = f"https://api.open-meteo.com/v1/forecast?latitude={lats}&longitude={lons}&current=temperature_2m&timezone=Europe%2FZurich"
    data = fetch_json(url)
    items = data if isinstance(data, list) else [data]
    temps = {}
    for idx, d in enumerate(items):
        if idx < len(SKI_COORDS) and d and "current" in d:
            temps[SKI_COORDS[idx][0]] = round(d["current"]["temperature_2m"])
    return temps

def get_news():
    ch = fetch_rss_items("https://www.rts.ch/info/suisse/?format=rss/news", limit=5)
    world = fetch_rss_items("https://www.rts.ch/info/monde/?format=rss/news", limit=5)
    sport = fetch_rss_items("https://www.rts.ch/sport/?format=rss/news", limit=10)
    return {
        "source": "live",
        "sourceLabel": f"RTS Info & Sport (flux officiels · {NOW_LABEL})",
        "date": NOW_LABEL,
        "ch": ch,
        "world": world,
        "sport": sport,
    }

def get_sports():
    leagues = [
        ("nhl", "🏒 NHL (heure suisse)", f"https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates={YMD_ESPN}"),
        ("sl", "🇨🇭 Super League (CH)", f"https://site.api.espn.com/apis/site/v2/sports/soccer/sui.1/scoreboard?dates={YMD_ESPN}"),
        ("lp", "⚽ Liga Portugal", f"https://site.api.espn.com/apis/site/v2/sports/soccer/por.1/scoreboard?dates={YMD_ESPN}"),
    ]
    groups = []
    for _, title, url in leagues:
        try:
            data = fetch_json(url)
            events = data.get("events") or []
            if events:
                matches = []
                for ev in events[:8]:
                    comp = (ev.get("competitions") or [{}])[0]
                    teams = comp.get("competitors") or []
                    home = next((t for t in teams if t.get("homeAway") == "home"), teams[0] if teams else {})
                    away = next((t for t in teams if t.get("homeAway") == "away"), teams[1] if len(teams) > 1 else {})
                    h_name = (home.get("team") or {}).get("shortDisplayName") or (home.get("team") or {}).get("name") or "?"
                    a_name = (away.get("team") or {}).get("shortDisplayName") or (away.get("team") or {}).get("name") or "?"
                    h_score = home.get("score", "-")
                    a_score = away.get("score", "-")
                    matches.append({"match": f"{h_name} – {a_name}", "score": f"{h_score}–{a_score}"})
                groups.append({"league": title, "date": Y_LABEL, "status": "yesterday", "label": "Hier", "matches": matches})
            else:
                groups.append({
                    "league": title,
                    "date": Y_LABEL,
                    "status": "none",
                    "label": "Hier",
                    "matches": [],
                    "emptyText": f"Aucun match programmé hier ({Y_LABEL}).",
                })
        except Exception as exc:
            groups.append({
                "league": title,
                "date": Y_LABEL,
                "status": "offline",
                "label": "Indisponible",
                "matches": [],
                "emptyText": f"Erreur lors de la récupération ({exc.__class__.__name__}).",
            })

    # Note explicite pour National League (pas d'API publique ESPN)
    groups.append({
        "league": "🏒 National League (CH)",
        "date": Y_LABEL,
        "status": "offline",
        "label": "Hors ligne",
        "matches": [],
        "emptyText": "Pas d'API publique ouverte pour la National League (CH).",
    })

    standings = {}
    for key, url in [
        ("sl", "https://site.api.espn.com/apis/v2/sports/soccer/sui.1/standings"),
        ("lp", "https://site.api.espn.com/apis/v2/sports/soccer/por.1/standings"),
    ]:
        try:
            data = fetch_json(url)
            entries = (((data.get("children") or [{}])[0]).get("standings") or {}).get("entries") or []
            rows = []
            for idx, e in enumerate(entries):
                stats = {s.get("name"): s.get("value") for s in (e.get("stats") or [])}
                diff_val = stats.get("pointDifferential")
                if diff_val is None:
                    diff_str = "0"
                else:
                    d_int = int(diff_val)
                    diff_str = f"+{d_int}" if d_int > 0 else str(d_int)
                rows.append({
                    "pos": idx + 1,
                    "team": (e.get("team") or {}).get("shortDisplayName") or (e.get("team") or {}).get("displayName") or "?",
                    "gp": int(stats.get("gamesPlayed") or 0),
                    "pts": int(stats.get("points") or 0),
                    "diff": diff_str,
                })
            if rows:
                standings[key] = rows
        except Exception:
            pass

    return groups, standings

def main():
    payload = {
        "generatedAt": NOW.isoformat(),
        "generatedLabel": NOW_LABEL,
        "yesterdayLabel": Y_LABEL,
        "weather": None,
        "pollen": None,
        "skiTemps": {},
        "news": None,
        "sports": [],
        "standings": {},
        "errors": [],
    }

    try:
        payload["weather"] = get_weather()
    except Exception as e:
        payload["errors"].append(f"weather: {e}")

    try:
        payload["pollen"] = get_pollen()
    except Exception as e:
        payload["errors"].append(f"pollen: {e}")

    try:
        payload["skiTemps"] = get_ski_temps()
    except Exception as e:
        payload["errors"].append(f"skiTemps: {e}")

    try:
        payload["news"] = get_news()
    except Exception as e:
        payload["errors"].append(f"news: {e}")

    try:
        sports, standings = get_sports()
        payload["sports"] = sports
        payload["standings"] = standings
    except Exception as e:
        payload["errors"].append(f"sports: {e}")

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"data.json généré le {NOW_LABEL} (erreurs: {len(payload['errors'])})")

if __name__ == "__main__":
    main()
