"""edylabs TV — playlist, link kontrolü ve EPG üretici.

GitHub Actions tarafından çalıştırılır.

Üretilen dosyalar:
  playlist.m3u / kanallar.m3u / filmler.m3u / diziler.m3u
  status.json   -> link kontrol sonuçları, kullanılan yedek adresler, EPG durumu
  epg.xml.gz    -> sadece senin kanallarının yayın akışı (XMLTV)
  epg_now.json  -> Xtream uygulamaları için kısa yayın akışı

Ortam değişkenleri:
  RUN_EPG=1     -> yayın akışını da güncelle
  EPG_CACHE=dir -> indirilen EPG kaynaklarının saklanacağı klasör (Actions önbelleği)
"""
import concurrent.futures as cf
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import re
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
DEFAULT_EPG_SOURCES = [
    "https://epgshare01.online/epgshare01/epg_ripper_TR1.xml.gz",
    "https://streams.uzunmuhalefet.com/epg/tr.xml",
]
DEFAULT_LINK_SOURCES = [
    "https://iptv-org.github.io/iptv/countries/tr.m3u",
    "https://iptv-org.github.io/iptv/languages/tur.m3u",
]
UTC = dt.timezone.utc


# ------------------------------------------------------------------ veri

def load():
    with open("channels.json", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        data = {"channels": data}
    data.setdefault("epg", "")
    data.setdefault("categories", {})
    for k in ("channels", "movies", "series"):
        data.setdefault(k, [])
    return data


def load_status():
    try:
        with open("status.json", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def q(s):
    return str(s or "").replace('"', "'")


def urls_of(c):
    return [u for u in [c.get("url")] + list(c.get("backups") or []) if u]


def ordered(items, order, key):
    idx = {c: i for i, c in enumerate(order or [])}
    return sorted(items, key=lambda x: idx.get(x.get(key) or "Diğer", len(idx)))


# ------------------------------------------------------------------ link kontrolü

def headers_for(item):
    h = {"User-Agent": UA}
    for o in item.get("opts", []):
        if o.startswith("#EXTVLCOPT:http-referrer="):
            h["Referer"] = o.split("=", 1)[1]
        elif o.startswith("#EXTVLCOPT:http-user-agent="):
            h["User-Agent"] = o.split("=", 1)[1]
    return h


def alive(url, headers):
    try:
        req = urllib.request.Request(url, headers={**headers, "Range": "bytes=0-511"})
        with urllib.request.urlopen(req, timeout=12) as r:
            r.read(512)
            return r.status < 400
    except Exception:
        return False


# ---- derin kontrol: liste → kalite → son parça (görüntü verisi) → yayın ilerliyor mu

def _get(url, headers, rng=None, limit=400000):
    h = dict(headers)
    if rng:
        h["Range"] = rng
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status, r.geturl(), r.read(limit)


def looks_like_media(b):
    if not b or len(b) < 4:
        return False
    if b[0] == 0x47 and (len(b) < 189 or b[188] == 0x47):
        return True
    if b[4:8] in (b"ftyp", b"styp", b"moof", b"sidx", b"moov"):
        return True
    if b[:3] == b"ID3":
        return True
    if b[0] == 0xFF and (b[1] & 0xF6) == 0xF0:
        return True
    if b[:4] == b"\x1a\x45\xdf\xa3":
        return True
    return False


def parse_media(text):
    lines = [l.strip() for l in text.splitlines()]
    segs = []
    for i, l in enumerate(lines):
        if l.startswith("#EXTINF"):
            j = i + 1
            while j < len(lines) and (not lines[j] or lines[j].startswith("#")):
                j += 1
            if j < len(lines):
                segs.append(lines[j])
    seq = re.search(r"#EXT-X-MEDIA-SEQUENCE:(\d+)", text)
    tgt = re.search(r"#EXT-X-TARGETDURATION:([\d.]+)", text)
    key = re.search(r"#EXT-X-KEY:[^\n]*METHOD=([A-Z0-9-]+)", text)
    return {"segs": segs, "seq": int(seq.group(1)) if seq else 0, "target": float(tgt.group(1)) if tgt else 6.0,
            "ended": "#EXT-X-ENDLIST" in text, "encrypted": bool(key and key.group(1) != "NONE")}


def deep_check(url, headers, freshness=True):
    import time
    from urllib.parse import urljoin
    from urllib.error import HTTPError
    t0 = time.time()
    info = {}

    def out(code, **extra):
        return {"ok": code == "ok", "code": code, "ms": int((time.time() - t0) * 1000), **info, **extra}

    try:
        st, base, buf = _get(url, headers)
        text = buf.decode("utf-8", "ignore")
        if not text.lstrip().startswith("#EXTM3U"):
            return out("ok", kind="direct") if looks_like_media(buf) else out("not_stream")
        media_url = base
        if "#EXT-X-STREAM-INF" in text:
            lines = [l.strip() for l in text.splitlines()]
            vars_ = []
            for i, l in enumerate(lines):
                if l.startswith("#EXT-X-STREAM-INF"):
                    j = i + 1
                    while j < len(lines) and (not lines[j] or lines[j].startswith("#")):
                        j += 1
                    res = re.search(r"RESOLUTION=(\d+)x(\d+)", l)
                    bw = re.search(r"[^-]BANDWIDTH=(\d+)", l)
                    if j < len(lines):
                        vars_.append({"uri": lines[j], "h": int(res.group(2)) if res else 0, "bw": int(bw.group(1)) if bw else 0})
            if not vars_:
                return out("empty")
            best = max(vars_, key=lambda v: v["h"])
            if best["h"]:
                info["res"] = "%dp" % best["h"]
            info["variants"] = len(vars_)
            pick = min(vars_, key=lambda v: v["bw"] or 1 << 60)
            media_url = urljoin(base, pick["uri"])
            try:
                st, media_url, buf = _get(media_url, headers)
            except HTTPError as e:
                return out("variant_%d" % e.code)
            text = buf.decode("utf-8", "ignore")
        m = parse_media(text)
        if not m["segs"]:
            return out("empty")
        seg = urljoin(media_url, m["segs"][-1])
        try:
            st, _, sb = _get(seg, headers, "bytes=0-1879", 4096)
        except HTTPError as e:
            return out("segment_%d" % e.code)
        if not sb or (not m["encrypted"] and not looks_like_media(sb)):
            return out("bad_segment")
        if m["ended"]:
            return out("ended")
        if freshness:
            time.sleep(min(max(m["target"], 2), 8) + 0.5)
            try:
                _, _, buf2 = _get(media_url, headers)
                m2 = parse_media(buf2.decode("utf-8", "ignore"))
                if m2["seq"] == m["seq"] and m2["segs"][-1:] == m["segs"][-1:]:
                    return out("frozen")
            except Exception:
                pass
        return out("ok")
    except HTTPError as e:
        return out("http_%d" % e.code)
    except Exception as e:
        name = type(e).__name__
        return out("timeout" if "timeout" in str(e).lower() or "timed out" in str(e).lower() or name in ("TimeoutError", "socket.timeout") else "error", detail=str(e)[:120])


def check_item(item):
    """(ana link çalışıyor mu, kullanılacak linkin sırası, ayrıntı)"""
    h = headers_for(item)
    urls = urls_of(item)
    first = None
    for i, u in enumerate(urls):
        r = deep_check(u, h)
        if first is None:
            first = r
        if r["ok"]:
            return (i == 0, i, {**r, "index": i, "primary": first["code"]})
    return (False, 0, {**(first or {"code": "error"}), "index": 0, "primary": (first or {}).get("code", "error")})


# ------------------------------------------------------------------ EPG

TR_MAP = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiuCGIOSUAIU")
NAME_NOISE = re.compile(r"\b(hd|fhd|uhd|sd|4k|tv|televizyon|tr|turkiye|turkey)\b")


def norm_id(s):
    s = (s or "").split("@")[0].strip().lower()
    return re.sub(r"[^a-z0-9.]", "", s.translate(TR_MAP))


def norm_name(s):
    s = unicodedata.normalize("NFKC", (s or "")).translate(TR_MAP).lower()
    s = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = NAME_NOISE.sub(" ", s)
    return re.sub(r"\s+", "", s)


def parse_time(s):
    # XMLTV: 20261213060000 +0300
    m = re.match(r"(\d{14})\s*([+-]\d{4})?", (s or "").strip())
    if not m:
        return None
    t = dt.datetime.strptime(m.group(1), "%Y%m%d%H%M%S")
    off = m.group(2) or "+0000"
    sign = 1 if off[0] == "+" else -1
    delta = dt.timedelta(hours=int(off[1:3]), minutes=int(off[3:5])) * sign
    return (t - delta).replace(tzinfo=UTC)


def fetch_source(url, cache_dir):
    """Kaynağı indirir (gün içinde önbellekten), XML baytlarını döndürür."""
    path = None
    if cache_dir:
        os.makedirs(cache_dir, exist_ok=True)
        key = hashlib.sha1((url + dt.date.today().isoformat()).encode()).hexdigest()[:16]
        path = os.path.join(cache_dir, key)
        if os.path.exists(path):
            with open(path, "rb") as f:
                raw = f.read()
            return gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    raw = b""
    for agent in (UA, "VLC/3.0.20 LibVLC/3.0.20"):   # bazı siteler sadece oynatıcılara cevap verir
        try:
            req = urllib.request.Request(url, headers={"User-Agent": agent, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=90) as r:
                raw = r.read()
            body = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
            if body.lstrip()[:7] in (b"#EXTM3U", b"<?xml v") or b"<tv" in body[:2000] or b"#EXTINF" in body[:5000]:
                break
        except Exception:
            if agent != UA:
                raise
    if path:
        with open(path, "wb") as f:
            f.write(raw)
    return gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw


def read_xmltv(xml_bytes, t0, t1):
    """{kaynak_kanal_id: {"names": [...], "icon": str, "progs": [...]}}"""
    chans = {}
    for _, el in ET.iterparse(io.BytesIO(xml_bytes), events=("end",)):
        if el.tag == "channel":
            cid = el.get("id") or ""
            ch = chans.setdefault(cid, {"names": [], "icon": "", "progs": []})
            ch["names"] += [d.text or "" for d in el.findall("display-name")]
            ic = el.find("icon")
            if ic is not None and not ch["icon"]:
                ch["icon"] = ic.get("src") or ""
            el.clear()
        elif el.tag == "programme":
            st, sp = parse_time(el.get("start")), parse_time(el.get("stop"))
            if st and sp and sp > t0 and st < t1:
                ch = chans.setdefault(el.get("channel") or "", {"names": [], "icon": "", "progs": []})
                ch["progs"].append({
                    "start": st, "stop": sp,
                    "title": (el.findtext("title") or "").strip(),
                    "desc": (el.findtext("desc") or "").strip(),
                    "cat": (el.findtext("category") or "").strip(),
                })
            el.clear()
    return chans


def epg_id_for(c):
    return c.get("tvg_id") or ("edy." + str(c.get("id", "")))


def build_epg(data, prev_status):
    sources = [s.strip() for s in (data.get("epg_sources") or []) if s and s.strip()]
    if not sources and data.get("epg"):
        sources = [data["epg"]]
    if not sources:
        sources = DEFAULT_EPG_SOURCES

    now = dt.datetime.now(UTC)
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)   # gün içinde sabit pencere
    t0, t1 = day - dt.timedelta(hours=6), day + dt.timedelta(days=3)

    cache_dir = os.environ.get("EPG_CACHE")
    src_info, parsed = [], []
    for url in sources:
        try:
            chans = read_xmltv(fetch_source(url, cache_dir), t0, t1)
            n_prog = sum(len(c["progs"]) for c in chans.values())
            src_info.append({"url": url, "ok": True, "channels": len(chans), "programmes": n_prog})
            parsed.append(chans)
        except Exception as e:
            src_info.append({"url": url, "ok": False, "error": str(e)[:200]})

    channels = [c for c in data["channels"] if c.get("enabled", True)]
    epg_map, out = {}, {}
    for c in channels:
        want_id, want_name = norm_id(c.get("tvg_id")), norm_name(c.get("name"))
        found = None
        for chans in parsed:                      # önce tvg-id, sonra isim; ilk kaynak önceliklidir
            for sid, ch in chans.items():
                if want_id and norm_id(sid) == want_id and ch["progs"]:
                    found = ch
                    break
            if found:
                break
        if not found and want_name:
            for chans in parsed:
                for sid, ch in chans.items():
                    if ch["progs"] and any(norm_name(n) == want_name for n in ch["names"] + [sid.split(".")[0]]):
                        found = ch
                        break
                if found:
                    break
        if found:
            eid = epg_id_for(c)
            epg_map[c["id"]] = eid
            if eid not in out:
                out[eid] = (c, found)

    # XMLTV çıktısı
    tv = ET.Element("tv", {"generator-info-name": "edylabs TV"})
    for eid, (c, ch) in out.items():
        ce = ET.SubElement(tv, "channel", {"id": eid})
        ET.SubElement(ce, "display-name").text = c.get("name", "")
        if c.get("logo") or ch["icon"]:
            ET.SubElement(ce, "icon", {"src": c.get("logo") or ch["icon"]})
    fmt = lambda t: t.strftime("%Y%m%d%H%M%S +0000")
    now_json = {}
    n0, n1 = day - dt.timedelta(hours=3), day + dt.timedelta(hours=48)
    for eid, (c, ch) in out.items():
        progs = sorted(ch["progs"], key=lambda p: p["start"])
        seen = set()
        for p in progs:
            if p["start"] in seen:
                continue
            seen.add(p["start"])
            pe = ET.SubElement(tv, "programme", {"start": fmt(p["start"]), "stop": fmt(p["stop"]), "channel": eid})
            ET.SubElement(pe, "title", {"lang": "tr"}).text = p["title"]
            if p["desc"]:
                ET.SubElement(pe, "desc", {"lang": "tr"}).text = p["desc"]
            if p["cat"]:
                ET.SubElement(pe, "category", {"lang": "tr"}).text = p["cat"]
            if p["stop"] > n0 and p["start"] < n1:
                now_json.setdefault(eid, []).append(
                    [int(p["start"].timestamp()), int(p["stop"].timestamp()), p["title"], p["desc"][:240]])

    xml_bytes = b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(tv, encoding="utf-8")
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:   # mtime=0: içerik aynıysa dosya da aynı
        gz.write(xml_bytes)
    with open("epg.xml.gz", "wb") as f:
        f.write(buf.getvalue())
    with open("epg_now.json", "w", encoding="utf-8") as f:
        json.dump(now_json, f, ensure_ascii=False, separators=(",", ":"))

    return {
        "updated": now.isoformat(timespec="seconds"),
        "sources": src_info,
        "matched": len(epg_map),
        "total": len(channels),
        "programmes": sum(len(v) for v in now_json.values()),
        "map": epg_map,
    }


# ------------------------------------------------------------------ çalışmayan kanallar için link bulma

def parse_m3u(text):
    out, cur = [], None
    for raw in text.splitlines():
        l = raw.strip()
        if not l:
            continue
        if l.startswith("#EXTINF"):
            at = lambda k: (re.search(k + r'="([^"]*)"', l) or [None, ""])[1]
            name = l.rsplit(",", 1)[-1].strip() if "," in l else ""
            cur = {"name": name, "tvg_id": at("tvg-id"), "opts": []}
            ua, rf = at("http-user-agent"), at("http-referrer")
            if ua:
                cur["opts"].append("#EXTVLCOPT:http-user-agent=" + ua)
            if rf:
                cur["opts"].append("#EXTVLCOPT:http-referrer=" + rf)
        elif l.startswith("#EXTVLCOPT") and cur is not None:
            if l not in cur["opts"]:
                cur["opts"].append(l)
        elif not l.startswith("#") and cur is not None:
            cur["url"] = l
            out.append(cur)
            cur = None
    return out


def load_link_pool(data, cache_dir):
    sources = [x.strip() for x in (data.get("link_sources") or []) if x and x.strip()] or DEFAULT_LINK_SOURCES
    pool, info = [], []
    for url in sources:
        try:
            raw = fetch_source(url, cache_dir)
            items = parse_m3u(raw.decode("utf-8", "ignore"))
            for it in items:
                it["src"] = url
            pool += items
            info.append({"url": url, "ok": True, "count": len(items)})
        except Exception as e:
            info.append({"url": url, "ok": False, "error": str(e)[:200]})
    return pool, info


def candidates_for(c, pool, limit=6):
    want_id, want_name = norm_id(c.get("tvg_id")), norm_name(c.get("name"))
    own = {u.strip().lower() for u in urls_of(c)}
    seen, out = set(), []
    for pass_ in (1, 2):
        for it in pool:
            u = (it.get("url") or "").strip()
            if not u or u.lower() in own or u.lower() in seen:
                continue
            hit = (pass_ == 1 and want_id and norm_id(it.get("tvg_id")) == want_id) or \
                  (pass_ == 2 and want_name and norm_name(it.get("name")) == want_name)
            if hit:
                seen.add(u.lower())
                out.append(it)
    return out[:limit]


def find_working(c, pool):
    for it in candidates_for(c, pool):
        r = deep_check(it["url"], headers_for(it))
        if r["ok"]:
            return {"url": it["url"], "opts": it.get("opts", []), "name": it.get("name"), "src": it.get("src"),
                    "res": r.get("res"), "at": dt.datetime.now(UTC).isoformat(timespec="seconds")}
    return None


# ------------------------------------------------------------------ m3u

def live_lines(data, active, epg_map, found=None):
    found = found or {}
    out = []
    chans = [c for c in data["channels"] if c.get("enabled", True) and c.get("url")]
    for c in ordered(chans, data["categories"].get("live"), "group"):
        urls = urls_of(c)
        url = urls[min(active.get(c.get("id"), 0), len(urls) - 1)]
        if c.get("id") in found:
            url = found[c["id"]]["url"]
        chno = ' tvg-chno="%s"' % q(c["chno"]) if c.get("chno") else ""
        tvg = epg_map.get(c.get("id")) or c.get("tvg_id") or ""
        out.append('#EXTINF:-1 tvg-id="%s"%s tvg-logo="%s" group-title="%s",%s'
                   % (q(tvg), chno, q(c.get("logo")), q(c.get("group") or "Diğer"), c.get("name", "")))
        out.extend(found[c["id"]].get("opts", []) if c.get("id") in found else c.get("opts", []))
        out.append(url)
    return out


def movie_lines(data):
    out = []
    movies = [m for m in data["movies"] if m.get("enabled", True) and m.get("url")]
    for m in ordered(movies, data["categories"].get("movie"), "category"):
        name = m.get("name", "") + (" (%s)" % m["year"] if m.get("year") else "")
        out.append('#EXTINF:-1 tvg-id="" tvg-logo="%s" tvg-type="movie" group-title="Filmler | %s",%s'
                   % (q(m.get("poster")), q(m.get("category") or "Diğer"), name))
        out.extend(m.get("opts", []))
        out.append(m["url"])
    return out


def series_lines(data):
    out = []
    for s in ordered([s for s in data["series"] if s.get("enabled", True)], data["categories"].get("series"), "category"):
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


# ------------------------------------------------------------------ ana akış

def main():
    data = load()
    prev = load_status()

    # 1) link kontrolü (kanallar yedekleriyle, filmler tek link)
    chans = [c for c in data["channels"] if c.get("enabled", True) and c.get("url") and c.get("id")]
    movies = [m for m in data["movies"] if m.get("enabled", True) and m.get("url") and m.get("id")]
    with cf.ThreadPoolExecutor(max_workers=16) as ex:
        ch_res = dict(zip([c["id"] for c in chans], ex.map(check_item, chans)))
        mv_res = dict(zip([m["id"] for m in movies], ex.map(lambda m: alive(m["url"], headers_for(m)), movies)))
    results = {k: v[0] for k, v in ch_res.items()}
    results.update(mv_res)
    active = {k: v[1] for k, v in ch_res.items() if v[1] > 0}
    details = {k: v[2] for k, v in ch_res.items()}

    # Hiçbir adresi çalışmayan kanallar için kaynak listelerde çalışan link ara
    dead = [c for c in chans if not ch_res[c["id"]][0] and c["id"] not in active]
    found, link_info = {}, []
    if dead and os.environ.get("FIND_LINKS", "1") == "1":
        pool, link_info = load_link_pool(data, os.environ.get("EPG_CACHE"))
        if pool:
            with cf.ThreadPoolExecutor(max_workers=8) as ex:
                for c, r in zip(dead, ex.map(lambda c: find_working(c, pool), dead)):
                    if r:
                        found[c["id"]] = r

    # 2) EPG (günde bir kez ya da istendiğinde; aksi halde önceki eşleşmeler korunur)
    epg = prev.get("epg") or {}
    if os.environ.get("RUN_EPG") == "1" or not os.path.exists("epg.xml.gz"):
        try:
            epg = build_epg(data, prev)
        except Exception as e:
            epg = {**epg, "error": str(e)[:300]}
    epg_map = epg.get("map") or {}

    # 3) m3u dosyaları
    pages = os.environ.get("PAGES_URL", "").rstrip("/")
    tvg = (pages + "/epg.xml.gz") if (pages and os.path.exists("epg.xml.gz")) else data.get("epg", "")
    header = '#EXTM3U url-tvg="%s"' % q(tvg) if tvg else "#EXTM3U"
    live, mov, ser = live_lines(data, active, epg_map, found), movie_lines(data), series_lines(data)
    write("playlist.m3u", header, live + mov + ser)
    write("kanallar.m3u", header, live)
    write("filmler.m3u", "#EXTM3U", mov)
    write("diziler.m3u", "#EXTM3U", ser)

    status = {
        "updated": dt.datetime.now(UTC).isoformat(timespec="seconds"),
        "results": results,
        "active": active,
        "details": details,
        "found": found,
        "link_sources": link_info,
        "epg": epg,
    }
    with open("status.json", "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, indent=1)

    count = lambda ls: sum(1 for l in ls if l.startswith("#EXTINF"))
    print("Kanal: %d, film: %d, dizi bölümü: %d" % (count(live), count(mov), count(ser)))
    bad = [(c["name"], details[c["id"]]["code"]) for c in chans if not ch_res[c["id"]][0] and c["id"] not in active]
    print("Yayın vermeyen: " + (", ".join("%s (%s)" % x for x in bad) or "yok"))
    print("Otomatik link bulunan: " + (", ".join(c["name"] for c in chans if c["id"] in found) or "yok"))
    print("Yedeğe geçen: " + (", ".join(c["name"] for c in chans if c["id"] in active) or "yok"))
    if epg:
        print("EPG: %s/%s kanal eşleşti, %s program" % (epg.get("matched"), epg.get("total"), epg.get("programmes")))
        for s in epg.get("sources", []):
            print("  - %s: %s" % (s["url"], "tamam (%s kanal)" % s.get("channels") if s.get("ok") else "HATA " + s.get("error", "")))


if __name__ == "__main__":
    main()
