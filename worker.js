/**
 * edylabs TV — Xtream Codes uyumlu sunucu (Cloudflare Worker)
 *
 * Panelin kaydettiği channels.json dosyasını GitHub'dan okur ve IPTV uygulamalarına
 * Xtream Codes API'si gibi cevap verir.
 *
 * Değişkenler (Settings → Variables and Secrets):
 *   DATA_URL   : https://raw.githubusercontent.com/KULLANICI/REPO/main/channels.json
 *   XT_USER    : yönetici kullanıcı adı (her zaman açık, süresiz, cihaz sınırı yok)
 *   XT_PASS    : yönetici şifresi (Secret)
 *   USERS_KEY  : panelin Kullanıcılar sayfasındaki anahtar (Secret)
 *   DEVICE_WINDOW_MIN (isteğe bağlı): bir cihazın "aktif" sayılacağı süre, dakika (varsayılan 180)
 *
 * Bağlantı (Settings → Bindings), isteğe bağlı:
 *   DB : D1 veritabanı — cihaz sınırı ve son görülme bilgisi için
 */

const CACHE_SECONDS = 60;
let dbReady = false;

export default {
  async fetch(request, env, ctx) {
    try {
      return await handle(request, env, ctx);
    } catch (err) {
      return json({ error: String((err && err.message) || err) }, 500);
    }
  },
};

/* ================================================================ yardımcılar */

const CORS = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "GET, POST, OPTIONS" };

function json(obj, status = 200) {
  return new Response(JSON.stringify(obj), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...CORS } });
}

// Metin kimlikleri sabit sayısal kimliklere çevirir (Xtream sayısal id ister)
function nid(s) {
  let h = 2166136261;
  for (const ch of String(s)) { h ^= ch.codePointAt(0); h = Math.imul(h, 16777619); }
  return ((h >>> 0) % 2000000000) + 1;
}

function extOf(url, fallback) {
  const m = String(url || "").match(/\.(m3u8|ts|mp4|mkv|avi|mov|m4v|webm|flv)(?:[?#]|$)/i);
  return m ? m[1].toLowerCase() : fallback;
}

// GitHub raw önbelleğini dakikada bir tazele
function bust(u) { return u + (u.includes("?") ? "&" : "?") + "t=" + Math.floor(Date.now() / 60000); }
function b64d(s) { return Uint8Array.from(atob(String(s).replace(/\s/g, "")), (c) => c.charCodeAt(0)); }
function b64u(s) { const b = new TextEncoder().encode(String(s || "")); let o = ""; for (const x of b) o += String.fromCharCode(x); return btoa(o); }
const sibling = (env, name) => (env.DATA_URL || "").replace(/channels\.json(\?.*)?$/, name);
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");

async function getJSON(url, ttl = CACHE_SECONDS) {
  const r = await fetch(bust(url), { cf: { cacheTtl: ttl, cacheEverything: true } });
  if (!r.ok) throw new Error(url.split("/").pop() + " okunamadı: " + r.status);
  return r.json();
}

/* ================================================================ veri */

async function loadData(env) {
  if (!env.DATA_URL) throw new Error("DATA_URL tanımlı değil");
  let d = await getJSON(env.DATA_URL);
  if (Array.isArray(d)) d = { channels: d };
  const cats = d.categories || {};
  const on = (x) => x && x.enabled !== false;
  return {
    epg: d.epg || "",
    channels: (d.channels || []).filter((c) => on(c) && c.url),
    movies: (d.movies || []).filter((m) => on(m) && m.url),
    series: (d.series || []).filter(on),
    catOrder: { live: cats.live || [], movie: cats.movie || [], series: cats.series || [] },
  };
}

async function loadStatus(env) {
  try { return await getJSON(sibling(env, "status.json")); } catch (e) { return {}; }
}

async function loadUsers(env) {
  if (!env.USERS_KEY || !env.DATA_URL) return [];
  const e = await getJSON(env.USERS_URL || sibling(env, "users.enc.json"), 30);
  const key = await crypto.subtle.importKey("raw", b64d(env.USERS_KEY), "AES-GCM", false, ["decrypt"]);
  const pt = await crypto.subtle.decrypt({ name: "AES-GCM", iv: b64d(e.iv) }, key, b64d(e.data));
  return JSON.parse(new TextDecoder().decode(pt)).users || [];
}

/* ================================================================ kullanıcı ve cihaz */

// Bitiş tarihi "YYYY-AA-GG": o günün sonuna kadar (Türkiye saati) geçerli
const expTs = (d) => (d ? Date.parse(d + "T23:59:59+03:00") : null);
const REASON = { bad: "Kullanıcı adı ya da şifre hatalı", disabled: "Hesap kapalı", expired: "Üyelik süresi doldu", devices: "Cihaz sınırına ulaşıldı" };

async function authUser(env, u, p) {
  if (!u || !p) return { ok: false, reason: "bad" };
  if (env.XT_USER && env.XT_PASS && u === env.XT_USER && p === env.XT_PASS)
    return { ok: true, admin: true, user: { username: u, live: true, movie: true, series: true, exp: "", max: 5 } };
  let users = [];
  try { users = await loadUsers(env); } catch (e) { users = []; }
  const x = users.find((z) => z.username === u && z.password === p);
  if (!x) return { ok: false, reason: "bad" };
  if (x.enabled === false) return { ok: false, reason: "disabled" };
  const t = expTs(x.exp);
  if (t && Date.now() > t) return { ok: false, reason: "expired", user: x };
  return { ok: true, user: x };
}

async function db(env) {
  if (!env.DB) return null;
  if (!dbReady) {
    await env.DB.prepare("CREATE TABLE IF NOT EXISTS sessions (username TEXT NOT NULL, device TEXT NOT NULL, ip TEXT, ua TEXT, first_seen INTEGER, last_seen INTEGER, PRIMARY KEY (username, device))").run();
    dbReady = true;
  }
  return env.DB;
}

const windowSec = (env) => (parseInt(env.DEVICE_WINDOW_MIN, 10) || 180) * 60;

/* Cihaz sınırı: aynı kullanıcı, pencere süresi içinde en fazla "max" farklı cihazdan bağlanabilir.
   Cihaz = IP + uygulama (User-Agent). Yönetici hesabı sayılmaz. D1 yoksa kontrol yapılmaz. */
async function deviceGate(env, request, A, ctx) {
  if (A.admin) return true;
  let D;
  try { D = await db(env); } catch (e) { return true; }
  if (!D) return true;
  try {
    const ip = request.headers.get("cf-connecting-ip") || "";
    const ua = (request.headers.get("user-agent") || "").slice(0, 200);
    const dev = hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(ip + "|" + ua))).slice(0, 16);
    const now = Math.floor(Date.now() / 1000);
    const { results } = await D.prepare("SELECT device, last_seen FROM sessions WHERE username = ? AND last_seen > ?")
      .bind(A.user.username, now - windowSec(env)).all();
    const known = (results || []).find((r) => r.device === dev);
    const max = Math.max(1, parseInt(A.user.max, 10) || 1);
    if (!known && (results || []).length >= max) return false;
    if (!known || now - known.last_seen > 60) {
      const w = D.prepare("INSERT INTO sessions (username, device, ip, ua, first_seen, last_seen) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(username, device) DO UPDATE SET ip = excluded.ip, ua = excluded.ua, last_seen = excluded.last_seen")
        .bind(A.user.username, dev, ip, ua, now, now).run();
      if (ctx && ctx.waitUntil) ctx.waitUntil(w); else await w;
    }
    return true;
  } catch (e) {
    return true; // veritabanı hatasında kullanıcıyı engelleme
  }
}

// Önce giriş, sonra cihaz kontrolü
async function gate(env, request, ctx, u, p) {
  const A = await authUser(env, u, p);
  if (!A.ok) return A;
  if (!(await deviceGate(env, request, A, ctx))) return { ok: false, reason: "devices", user: A.user };
  return A;
}

// Kullanıcının paketine göre içeriği daralt
function permit(D, user) {
  return {
    ...D,
    channels: user.live === false ? [] : D.channels,
    movies: user.movie === false ? [] : D.movies,
    series: user.series === false ? [] : D.series,
  };
}

/* ================================================================ panel için yönetici API'si
   İstekler USERS_KEY ile HMAC imzalıdır: X-Edy-Ts (unix sn) ve X-Edy-Sig = HMAC-SHA256(USERS_KEY, "edy-admin:" + ts) */

async function adminOK(env, request) {
  if (!env.USERS_KEY) return false;
  const ts = parseInt(request.headers.get("x-edy-ts") || "0", 10);
  const sig = (request.headers.get("x-edy-sig") || "").toLowerCase();
  if (!ts || Math.abs(Date.now() / 1000 - ts) > 300 || !sig) return false;
  const key = await crypto.subtle.importKey("raw", b64d(env.USERS_KEY), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const want = hex(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode("edy-admin:" + ts)));
  if (want.length !== sig.length) return false;
  let diff = 0;
  for (let i = 0; i < want.length; i++) diff |= want.charCodeAt(i) ^ sig.charCodeAt(i);
  return diff === 0;
}

const maskIp = (ip) => (ip.includes(":") ? ip.split(":").slice(0, 3).join(":") + ":…" : ip.split(".").slice(0, 2).join(".") + ".*.*");
function shortUa(ua) {
  const m = ua.match(/(TiviMate|IPTV ?Smarters|Smarters|GSE|VLC|Kodi|OTT ?Navigator|Perfect ?Player|SmartIPTV|Televizo|IPTVX|iMPlayer|Sparkle|ExoPlayer|okhttp|Lavf|AppleCoreMedia|Safari|Chrome|Firefox)[^ ;)]*/i);
  const os = ua.match(/(Android|iPhone|iPad|Mac OS X|Windows|Tizen|webOS|Linux)/i);
  return [m ? m[0] : "", os ? os[1] : ""].filter(Boolean).join(" · ") || "Bilinmeyen uygulama";
}

async function adminApi(env, request, path, q) {
  if (!(await adminOK(env, request))) return json({ error: "yetkisiz" }, 401);
  const D = await db(env).catch(() => null);
  if (!D) return json({ error: "no_db", message: "D1 veritabanı bağlı değil" }, 200);
  const now = Math.floor(Date.now() / 1000), win = windowSec(env);
  if (path === "/admin/sessions") {
    const { results } = await D.prepare("SELECT username, device, ip, ua, first_seen, last_seen FROM sessions ORDER BY last_seen DESC LIMIT 2000").all();
    const users = {};
    for (const r of results || []) {
      const u = (users[r.username] = users[r.username] || { last_seen: 0, devices: [] });
      u.last_seen = Math.max(u.last_seen, r.last_seen);
      u.devices.push({ device: r.device, ip: maskIp(r.ip || ""), app: shortUa(r.ua || ""), first_seen: r.first_seen, last_seen: r.last_seen, active: r.last_seen > now - win });
    }
    return json({ now, window_min: win / 60, users });
  }
  if (path === "/admin/reset" && request.method === "POST") {
    const user = q.get("user") || "", dev = q.get("device") || "";
    if (!user) return json({ error: "user gerekli" }, 400);
    if (dev) await D.prepare("DELETE FROM sessions WHERE username = ? AND device = ?").bind(user, dev).run();
    else await D.prepare("DELETE FROM sessions WHERE username = ?").bind(user).run();
    return json({ ok: true });
  }
  return json({ error: "bulunamadı" }, 404);
}

/* ================================================================ kategoriler ve listeler */

function categoryList(type, order, items, key) {
  const names = [...order];
  for (const it of items) { const c = it[key] || "Diğer"; if (!names.includes(c)) names.push(c); }
  const used = new Set(items.map((it) => it[key] || "Diğer"));
  return names.filter((n) => used.has(n)).map((n) => ({ category_id: String(nid(type + ":" + n)), category_name: n, parent_id: 0 }));
}

function sortByCat(items, order, key) {
  const idx = (c) => { const i = order.indexOf(c || "Diğer"); return i < 0 ? 1e6 : i; };
  return items.map((x, i) => [x, i]).sort((a, b) => idx(a[0][key]) - idx(b[0][key]) || a[1] - b[1]).map((p) => p[0]);
}

const NOW = () => String(Math.floor(Date.now() / 1000));
const epgIdOf = (c, S) => (S.epg && S.epg.map && S.epg.map[c.id]) || c.tvg_id || "";

function liveStreams(D, S) {
  return sortByCat(D.channels, D.catOrder.live, "group").map((c, i) => ({
    num: i + 1, name: c.name, stream_type: "live", stream_id: nid(c.id || c.url), stream_icon: c.logo || "",
    epg_channel_id: epgIdOf(c, S), added: NOW(), is_adult: 0,
    category_id: String(nid("live:" + (c.group || "Diğer"))), category_ids: [nid("live:" + (c.group || "Diğer"))],
    custom_sid: "", tv_archive: 0, direct_source: "", tv_archive_duration: 0,
  }));
}

function vodStreams(D) {
  return sortByCat(D.movies, D.catOrder.movie, "category").map((m, i) => ({
    num: i + 1, name: m.year ? `${m.name} (${m.year})` : m.name, title: m.name, year: m.year || "",
    stream_type: "movie", stream_id: nid(m.id || m.url), stream_icon: m.poster || "", rating: "", rating_5based: 0,
    added: NOW(), is_adult: 0, category_id: String(nid("movie:" + (m.category || "Diğer"))), category_ids: [nid("movie:" + (m.category || "Diğer"))],
    container_extension: extOf(m.url, "mp4"), custom_sid: "", direct_source: "",
  }));
}

function seriesList(D) {
  return sortByCat(D.series, D.catOrder.series, "category").map((s, i) => ({
    num: i + 1, name: s.name, title: s.name, year: s.year || "", series_id: nid(s.id || s.name), cover: s.poster || "",
    plot: s.desc || "", cast: "", director: "", genre: s.category || "", releaseDate: "", release_date: "", last_modified: NOW(),
    rating: "", rating_5based: 0, backdrop_path: s.poster ? [s.poster] : [], youtube_trailer: "", episode_run_time: "",
    category_id: String(nid("series:" + (s.category || "Diğer"))), category_ids: [nid("series:" + (s.category || "Diğer"))],
  }));
}

function seriesInfo(D, sid, base, u, p) {
  const s = D.series.find((x) => nid(x.id || x.name) === sid);
  if (!s) return { seasons: [], info: {}, episodes: {} };
  const pad = (n) => String(n).padStart(2, "0");
  const eps = (s.episodes || []).filter((e) => e.url)
    .map((e) => ({ ...e, _s: parseInt(e.season, 10) || 1, _e: parseInt(e.episode, 10) || 0 }))
    .sort((a, b) => a._s - b._s || a._e - b._e);
  const episodes = {};
  for (const e of eps) {
    const ext = extOf(e.url, "mp4"), id = nid(e.id || e.url);
    const base_t = `${s.name} S${pad(e._s)}E${pad(e._e)}`;
    (episodes[e._s] = episodes[e._s] || []).push({
      id: String(id), episode_num: e._e, title: e.title ? `${base_t} - ${e.title}` : base_t, container_extension: ext,
      info: { movie_image: s.poster || "", plot: "", name: e.title || "" }, custom_sid: "", added: NOW(), season: e._s,
      direct_source: `${base}/series/${u}/${p}/${id}.${ext}`,
    });
  }
  const seasons = Object.keys(episodes).map((n) => ({ season_number: Number(n), name: `${n}. Sezon`, episode_count: episodes[n].length, cover: s.poster || "", cover_big: s.poster || "", air_date: "", overview: "" }));
  return {
    seasons,
    info: { name: s.name, cover: s.poster || "", plot: s.desc || "", cast: "", director: "", genre: s.category || "", releaseDate: "", last_modified: NOW(),
      rating: "", rating_5based: 0, backdrop_path: s.poster ? [s.poster] : [], youtube_trailer: "", episode_run_time: "", category_id: String(nid("series:" + (s.category || "Diğer"))) },
    episodes,
  };
}

function vodInfo(D, vid) {
  const m = D.movies.find((x) => nid(x.id || x.url) === vid);
  if (!m) return { info: {}, movie_data: {} };
  return {
    info: { movie_image: m.poster || "", cover_big: m.poster || "", name: m.name, o_name: m.name, plot: m.desc || "", description: m.desc || "",
      releasedate: m.year || "", year: m.year || "", genre: m.category || "", cast: "", director: "", rating: "", duration_secs: 0, duration: "", backdrop_path: m.poster ? [m.poster] : [] },
    movie_data: { stream_id: nid(m.id || m.url), name: m.name, added: NOW(), category_id: String(nid("movie:" + (m.category || "Diğer"))),
      container_extension: extOf(m.url, "mp4"), custom_sid: "", direct_source: "" },
  };
}

/* ================================================================ EPG */

function trTime(ts) { // Türkiye saatiyle "YYYY-AA-GG SS:DD:ss"
  return new Date((ts + 3 * 3600) * 1000).toISOString().replace("T", " ").slice(0, 19);
}

async function shortEpg(env, D, S, streamId, limit, all) {
  const c = D.channels.find((x) => nid(x.id || x.url) === streamId);
  if (!c) return { epg_listings: [] };
  const eid = epgIdOf(c, S);
  let now = {};
  try { now = await getJSON(sibling(env, "epg_now.json"), 300); } catch (e) { now = {}; }
  const t = Math.floor(Date.now() / 1000);
  let rows = (now[eid] || []).filter((r) => all || r[1] > t);
  if (!all) rows = rows.slice(0, limit || 4);
  return {
    epg_listings: rows.map(([st, sp, title, desc], i) => ({
      id: String(nid(eid + st)), epg_id: String(nid(eid)), title: b64u(title), lang: "tr", start: trTime(st), end: trTime(sp),
      description: b64u(desc), channel_id: eid, start_timestamp: String(st), stop_timestamp: String(sp),
      now_playing: st <= t && sp > t ? 1 : 0, has_archive: 0,
    })),
  };
}

async function xmltv(env, D) {
  const r = await fetch(bust(sibling(env, "epg.xml.gz")), { cf: { cacheTtl: 600, cacheEverything: true } });
  if (r.ok) {
    return new Response(r.body, { headers: { "content-type": "application/xml; charset=utf-8", "content-encoding": "gzip", "cache-control": "public, max-age=600", ...CORS }, encodeBody: "manual" });
  }
  if (D.epg) return Response.redirect(D.epg, 302);
  return new Response('<?xml version="1.0" encoding="UTF-8"?><tv></tv>', { headers: { "content-type": "application/xml" } });
}

/* ================================================================ yönlendirme */

async function handle(request, env, ctx) {
  const url = new URL(request.url);
  const base = url.origin;
  const q = url.searchParams;
  const path = url.pathname.replace(/\/+$/, "") || "/";

  if (request.method === "OPTIONS") return new Response(null, { headers: CORS });

  if (path.startsWith("/admin/")) return adminApi(env, request, path, q);

  /* ----- player_api.php ----- */
  if (path === "/player_api.php") {
    const u = q.get("username") || "", p = q.get("password") || "";
    const A = await gate(env, request, ctx, u, p);
    if (!A.ok) return json({ user_info: { auth: 0, status: A.reason === "expired" ? "Expired" : "Disabled", message: REASON[A.reason], exp_date: A.user && A.user.exp ? String(expTs(A.user.exp) / 1000) : null } });
    const action = q.get("action") || "";
    if (action === "") {
      return json({
        user_info: { username: u, password: p, message: "edylabs TV", auth: 1, status: "Active", exp_date: A.user.exp ? String(expTs(A.user.exp) / 1000) : null,
          is_trial: "0", active_cons: "0", created_at: "1700000000", max_connections: String(A.user.max || 1), allowed_output_formats: ["m3u8", "ts"] },
        server_info: { url: url.hostname, port: "443", https_port: "443", server_protocol: "https", rtmp_port: "0", timezone: "Europe/Istanbul",
          timestamp_now: Math.floor(Date.now() / 1000), time_now: trTime(Math.floor(Date.now() / 1000)), xui: true, version: "1.1" },
      });
    }
    const [D0, S] = await Promise.all([loadData(env), action === "get_live_streams" || action.includes("epg") || action === "get_simple_data_table" ? loadStatus(env) : Promise.resolve({})]);
    const D = permit(D0, A.user);
    const catId = q.get("category_id");
    const byCat = (arr) => (catId ? arr.filter((x) => x.category_id === catId) : arr);
    switch (action) {
      case "get_live_categories": return json(categoryList("live", D.catOrder.live, D.channels, "group"));
      case "get_vod_categories": return json(categoryList("movie", D.catOrder.movie, D.movies, "category"));
      case "get_series_categories": return json(categoryList("series", D.catOrder.series, D.series, "category"));
      case "get_live_streams": return json(byCat(liveStreams(D, S)));
      case "get_vod_streams": return json(byCat(vodStreams(D)));
      case "get_series": return json(byCat(seriesList(D)));
      case "get_series_info": return json(seriesInfo(D, parseInt(q.get("series_id"), 10), base, u, p));
      case "get_vod_info": return json(vodInfo(D, parseInt(q.get("vod_id"), 10)));
      case "get_short_epg": return json(await shortEpg(env, D, S, parseInt(q.get("stream_id"), 10), parseInt(q.get("limit"), 10) || 4, false));
      case "get_simple_data_table": return json(await shortEpg(env, D, S, parseInt(q.get("stream_id"), 10), 0, true));
      default: return json([]);
    }
  }

  /* ----- get.php (kişiye özel m3u) ----- */
  if (path === "/get.php") {
    const A = await gate(env, request, ctx, q.get("username"), q.get("password"));
    if (!A.ok) return new Response(REASON[A.reason], { status: 403 });
    const [D0, S] = await Promise.all([loadData(env), loadStatus(env)]);
    const D = permit(D0, A.user);
    const u = encodeURIComponent(q.get("username")), p = encodeURIComponent(q.get("password"));
    const qa = (s) => String(s || "").replace(/"/g, "'");
    const ext = q.get("output") === "ts" ? "ts" : "m3u8";
    const out = [`#EXTM3U url-tvg="${base}/xmltv.php?username=${u}&password=${p}"`];
    for (const c of sortByCat(D.channels, D.catOrder.live, "group")) {
      out.push(`#EXTINF:-1 tvg-id="${qa(epgIdOf(c, S))}" tvg-name="${qa(c.name)}" tvg-logo="${qa(c.logo)}" group-title="${qa(c.group || "Diğer")}",${c.name}`);
      out.push(`${base}/live/${u}/${p}/${nid(c.id || c.url)}.${ext}`);
    }
    for (const m of sortByCat(D.movies, D.catOrder.movie, "category")) {
      out.push(`#EXTINF:-1 tvg-name="${qa(m.name)}" tvg-logo="${qa(m.poster)}" group-title="Filmler | ${qa(m.category || "Diğer")}",${m.name}${m.year ? ` (${m.year})` : ""}`);
      out.push(`${base}/movie/${u}/${p}/${nid(m.id || m.url)}.${extOf(m.url, "mp4")}`);
    }
    for (const s of sortByCat(D.series, D.catOrder.series, "category")) {
      const info = seriesInfo(D, nid(s.id || s.name), base, u, p);
      for (const season of Object.keys(info.episodes)) for (const e of info.episodes[season]) {
        out.push(`#EXTINF:-1 tvg-name="${qa(e.title)}" tvg-logo="${qa(s.poster)}" group-title="Diziler | ${qa(s.name)}",${e.title}`);
        out.push(e.direct_source);
      }
    }
    return new Response(out.join("\n") + "\n", { headers: { "content-type": "audio/x-mpegurl; charset=utf-8", "content-disposition": 'inline; filename="playlist.m3u"' } });
  }

  /* ----- xmltv.php (EPG) ----- */
  if (path === "/xmltv.php") {
    const A = await authUser(env, q.get("username"), q.get("password"));
    if (!A.ok) return new Response(REASON[A.reason], { status: 403 });
    return xmltv(env, await loadData(env));
  }

  /* ----- /durum: kurulum kontrolü — sadece yönetici ----- */
  if (path === "/durum") {
    const okAdmin = env.XT_USER && env.XT_PASS && q.get("username") === env.XT_USER && q.get("password") === env.XT_PASS;
    if (!okAdmin) return new Response("Bulunamadı", { status: 404 });
    const out = { DATA_URL: env.DATA_URL ? "tanımlı" : "EKSİK", XT_USER: "tanımlı", XT_PASS: "tanımlı", USERS_KEY: "EKSİK" };
    try { const D = await loadData(env); out.kanal_listesi = `okundu (${D.channels.length} kanal, ${D.movies.length} film, ${D.series.length} dizi)`; }
    catch (e) { out.kanal_listesi = "OKUNAMADI: " + e.message; }
    if (env.USERS_KEY) {
      try { const k = b64d(env.USERS_KEY); out.USERS_KEY = k.length === 32 ? "tanımlı (biçim doğru)" : `BİÇİM HATALI (${k.length} bayt, 32 olmalı)`; }
      catch (e) { out.USERS_KEY = "BİÇİM HATALI — panelden tekrar kopyala"; }
      try { const users = await loadUsers(env); out.sifre_cozme = `BAŞARILI (${users.length} kullanıcı)`; }
      catch (e) { out.sifre_cozme = "BAŞARISIZ — Cloudflare'deki USERS_KEY paneldekiyle aynı değil ya da users.enc.json yok (" + e.message + ")"; }
    }
    const S = await loadStatus(env);
    out.link_kontrolu = S.updated ? `son kontrol ${trTime(Math.floor(Date.parse(S.updated) / 1000))}, yedeğe geçen ${Object.keys(S.active || {}).length} kanal` : "henüz yok";
    out.yayin_akisi = S.epg && S.epg.updated ? `${S.epg.matched}/${S.epg.total} kanal eşleşti, ${S.epg.programmes} program` : "henüz yok";
    if (!env.DB) out.cihaz_siniri = "KAPALI — D1 veritabanı bağlı değil (Settings → Bindings → D1, değişken adı DB)";
    else {
      try { const D = await db(env); const r = await D.prepare("SELECT COUNT(*) AS n FROM sessions WHERE last_seen > ?").bind(Math.floor(Date.now() / 1000) - windowSec(env)).first(); out.cihaz_siniri = `AÇIK (şu an ${r.n} aktif cihaz, pencere ${windowSec(env) / 60} dk)`; }
      catch (e) { out.cihaz_siniri = "HATA: " + e.message; }
    }
    return new Response(JSON.stringify(out, null, 2), { headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
  }

  /* ----- yayın adresleri: /live|movie|series/kullanıcı/şifre/id.uzantı  veya  /kullanıcı/şifre/id ----- */
  const m = path.match(/^\/(?:(live|movie|series)\/)?([^/]+)\/([^/]+)\/(\d+)(?:\.[a-z0-9]+)?$/i);
  if (m) {
    const [, kind = "live", u, p, idStr] = m;
    const A = await gate(env, request, ctx, decodeURIComponent(u), decodeURIComponent(p));
    if (!A.ok) return new Response(REASON[A.reason], { status: 403 });
    const id = parseInt(idStr, 10);
    const D = permit(await loadData(env), A.user);
    let target = null;
    if (kind === "live") {
      const c = D.channels.find((x) => nid(x.id || x.url) === id);
      if (c) {
        const urls = [c.url, ...(c.backups || [])].filter(Boolean);
        const S = await loadStatus(env);
        const i = (S.active && S.active[c.id]) || 0;
        target = urls[Math.min(i, urls.length - 1)];
      }
    } else if (kind === "movie") {
      const x = D.movies.find((z) => nid(z.id || z.url) === id);
      target = x && x.url;
    } else {
      for (const s of D.series) { const e = (s.episodes || []).find((z) => nid(z.id || z.url) === id); if (e) { target = e.url; break; } }
    }
    if (!target) return new Response("Bulunamadı", { status: 404 });
    return Response.redirect(target, 302);
  }

  if (path === "/") {
    return new Response("edylabs TV Xtream sunucusu çalışıyor.\nUygulamaya bu adresi, kullanıcı adını ve şifreni gir.\n", { headers: { "content-type": "text/plain; charset=utf-8" } });
  }
  return new Response("Bulunamadı", { status: 404 });
}
