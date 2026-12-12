"""channels.json'dan playlist.m3u üretir ve linkleri kontrol edip status.json yazar."""
import json
import datetime
import concurrent.futures as cf
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"


def load():
    with open("channels.json", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):  # eski format desteği
        data = {"epg": "", "channels": data}
    return data


def check(c):
    headers = {"User-Agent": UA}
    for o in c.get("opts", []):
        if o.startswith("#EXTVLCOPT:http-referrer="):
            headers["Referer"] = o.split("=", 1)[1]
        elif o.startswith("#EXTVLCOPT:http-user-agent="):
            headers["User-Agent"] = o.split("=", 1)[1]
    try:
        req = urllib.request.Request(c["url"], headers=headers)
        with urllib.request.urlopen(req, timeout=12) as r:
            r.read(512)
            return r.status < 400
    except Exception:
        return False


def esc(s):
    return str(s or "").replace('"', "'")


def main():
    data = load()
    chans = data.get("channels", [])
    active = [c for c in chans if c.get("enabled", True) and c.get("url")]

    lines = ['#EXTM3U url-tvg="%s"' % esc(data["epg"]) if data.get("epg") else "#EXTM3U"]
    for c in active:
        lines.append(
            '#EXTINF:-1 tvg-id="%s"%s tvg-logo="%s" group-title="%s",%s'
            % (
                esc(c.get("tvg_id")),
                ' tvg-chno="%s"' % esc(c["chno"]) if c.get("chno") else "",
                esc(c.get("logo")),
                esc(c.get("group") or "Diğer"),
                c.get("name", ""),
            )
        )
        lines.extend(c.get("opts", []))
        lines.append(c["url"])
    with open("playlist.m3u", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with cf.ThreadPoolExecutor(max_workers=16) as ex:
        results = dict(zip([c["id"] for c in active], ex.map(check, active)))
    status = {
        "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "results": results,
    }
    with open("status.json", "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, indent=1)

    dead = [c["name"] for c in active if not results.get(c["id"])]
    print(f"{len(active)} kanal yazıldı. Yanıt vermeyen: {', '.join(dead) or 'yok'}")


if __name__ == "__main__":
    main()
