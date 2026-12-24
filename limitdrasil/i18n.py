"""All text the user sees. To add a language, copy one block and translate it."""
import locale

TEXT = {
    "en": {
        "language": "English",
        "hours": "{n}-hour", "days": "{n}-day", "weekly": "Weekly", "monthly": "Monthly", "limit": "Limit",
        "resets": "resets in {t}", "resetting": "resetting…",
        "d": "d", "h": "h", "m": "m",
        "loading": "Loading…", "stale": "not up to date",
        "failed": "Could not read the limit", "unsupported": "Update this tool to see limits",
        "no_limits": "No limit data. Are you signed in?",
        "none": "No supported AI tool found", "all_hidden": "Right-click to pick a tool",
        "m_theme": "Theme", "m_size": "Size", "m_language": "Language", "m_tools": "AI tools",
        "experimental": "{name} (experimental)", "tag": "experimental",
        "missing": "{name}: not installed, open its page…",
        "m_top": "Always on top", "m_refresh": "Refresh now", "m_quit": "Quit",
    },
    "tr": {
        "language": "Türkçe",
        "hours": "{n} saatlik", "days": "{n} günlük", "weekly": "Haftalık", "monthly": "Aylık", "limit": "Limit",
        "resets": "{t} sonra yenilenir", "resetting": "yenileniyor…",
        "d": " gün", "h": " sa", "m": " dk",
        "loading": "Yükleniyor…", "stale": "güncel değil",
        "failed": "Limit okunamadı", "unsupported": "Limit için bu aracı güncelle",
        "no_limits": "Limit verisi yok. Giriş yaptın mı?",
        "none": "Desteklenen AI aracı bulunamadı", "all_hidden": "Araç seçmek için sağ tıkla",
        "m_theme": "Tema", "m_size": "Boyut", "m_language": "Dil", "m_tools": "AI araçları",
        "experimental": "{name} (deneysel)", "tag": "deneysel",
        "missing": "{name}: kurulu değil, sayfasını aç…",
        "m_top": "Hep üstte", "m_refresh": "Şimdi yenile", "m_quit": "Çıkış",
    },
}


def system_language():
    try:
        name = (locale.getlocale()[0] or "").lower()
    except ValueError:
        name = ""
    return "tr" if name.startswith(("tr", "turkish")) else "en"


def window_name(t, limit):
    m = limit.minutes
    if not m:
        name = t["limit"]
    elif m == 10080:
        name = t["weekly"]
    elif 40320 <= m <= 44640:
        name = t["monthly"]
    elif m >= 1440:
        name = t["days"].format(n=round(m / 1440))
    else:
        name = t["hours"].format(n=f"{m / 60:g}")
    return f"{name} · {limit.detail}" if limit.detail else name


def time_left(t, seconds):
    minutes = max(1, int(seconds // 60))
    d, h, m = minutes // 1440, minutes % 1440 // 60, minutes % 60
    parts = [(d, "d"), (h, "h")] if d else [(h, "h"), (m, "m")]
    return " ".join(f"{n}{t[unit]}" for n, unit in parts if n)


def reset_text(t, limit, now):
    if not limit.resets_at:
        return ""
    left = limit.resets_at - now
    return t["resets"].format(t=time_left(t, left)) if left > 0 else t["resetting"]
