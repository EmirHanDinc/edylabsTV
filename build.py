"""channels.json'dan playlist dosyalarını üretir, linkleri kontrol edip status.json yazar.

Üretilen dosyalar:
  playlist.m3u  -> kanallar + filmler + diziler
  kanallar.m3u  -> sadece canlı kanallar
  filmler.m3u   -> sadece filmler
  diziler.m3u   -> sadece dizi bölümleri
"""
import json
import datetime
import concurrent.futures as cf
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"


def load():
    with open("channels.json", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):  # eski format
        data = {"channels": data}
    data.setdefault("epg", "")
    data.setdefault("categories", {})
    for k in ("channels", "movies", "series"):
        data.setdefault(k, [])
    return data


def ordered(items, order, key):
    """Öğeleri kategori sırasına göre (kararlı) sıralar."""
    idx = {c: i for i, c in enumerate(order or [])}
    return sorted(items, key=lambda x: idx.get(x.get(key) or "Diğer", len(idx)))


def q(s):
    return str(s or "").replace('"', "'")


def live_lines(data):
    out = []
    chans = [c for c in data["channels"] if c.get("enabled", True) and c.get("url")]
    for c in ordered(chans, data["categories"].get("live"), "group"):
        chno = ' tvg-chno="%s"' % q(c["chno"]) if c.get("chno") else ""
        out.append('#EXTINF:-1 tvg-id="%s"%s tvg-logo="%s" group-title="%s",%s'
                   % (q(c.get("tvg_id")), chno, q(c.get("logo")), q(c.get("group") or "Diğer"), c.get("name", "")))
        out.extend(c.get("opts", []))
        out.append(c["url"])
    return out


def movie_lines(data):
    out = []
    movies = [m for m in data["movies"] if m.get("enabled", True) and m.get("url")]
    for m in ordered(movies, data["categories"].get("movie"), "category"):
        name = m.get("name", "")
        if m.get("year"):
            name += " (%s)" % m["year"]
        out.append('#EXTINF:-1 tvg-id="" tvg-logo="%s" tvg-type="movie" group-title="Filmler | %s",%s'
                   % (q(m.get("poster")), q(m.get("category") or "Diğer"), name))
        out.extend(m.get("opts", []))
        out.append(m["url"])
    return out


def series_lines(data):
    out = []
    shows = [s for s in data["series"] if s.get("enabled", True)]
    for s in ordered(shows, data["categories"].get("series"), "category"):
        eps = sorted((e for e in s.get("episodes", []) if e.get("url")),
                     key=lambda e: (int(e.get("season") or 1), int(e.get("episode") or 0)))
        for e in eps:
            name = "%s S%02d E%02d" % (s.get("name", ""), int(e.get("season") or 1), int(e.get("episode") or 0))
            if e.get("title"):
                name += " - " + e["title"]
            out.append('#EXTINF:-1 tvg-id="" tvg-logo="%s" tvg-type="series" group-title="Diziler | %s",%s'
                       % (q(s.get("poster")), q(s.get("name")), name))
            out.extend(e.get("opts", []))
            out.append(e["url"])
    return out


def write(path, header, lines):
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join([header] + lines) + "\n")


def check(item):
    headers = {"User-Agent": UA}
    for o in item.get("opts", []):
        if o.startswith("#EXTVLCOPT:http-referrer="):
            headers["Referer"] = o.split("=", 1)[1]
        elif o.startswith("#EXTVLCOPT:http-user-agent="):
            headers["User-Agent"] = o.split("=", 1)[1]
    try:
        req = urllib.request.Request(item["url"], headers={**headers, "Range": "bytes=0-511"})
        with urllib.request.urlopen(req, timeout=12) as r:
            r.read(512)
            return r.status < 400
    except Exception:
        return False


def main():
    data = load()
    header = '#EXTM3U url-tvg="%s"' % q(data["epg"]) if data.get("epg") else "#EXTM3U"
    live, mov, ser = live_lines(data), movie_lines(data), series_lines(data)
    write("playlist.m3u", header, live + mov + ser)
    write("kanallar.m3u", header, live)
    write("filmler.m3u", "#EXTM3U", mov)
    write("diziler.m3u", "#EXTM3U", ser)

    # Link kontrolü: kanallar ve filmler (dizi bölümleri çok sayıda olabileceği için kontrol edilmez)
    targets = [x for x in data["channels"] + data["movies"] if x.get("enabled", True) and x.get("url") and x.get("id")]
    with cf.ThreadPoolExecutor(max_workers=16) as ex:
        results = dict(zip([x["id"] for x in targets], ex.map(check, targets)))
    status = {
        "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "results": results,
    }
    with open("status.json", "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, indent=1)

    dead = [x["name"] for x in targets if not results.get(x["id"])]
    count = lambda ls: sum(1 for l in ls if l.startswith("#EXTINF"))
    print("Kanal: %d, film: %d, dizi bölümü: %d" % (count(live), count(mov), count(ser)))
    print("Yanıt vermeyen: " + (", ".join(dead) or "yok"))


if __name__ == "__main__":
    main()
