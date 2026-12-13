"""ClipFlow web server. Run with:  python -m studio.server

Public pages:  /  /login  /signup          The app:  /app  (signed-in users only)
Everything under /api, /media and /oauth needs a session, except /api/auth/* and /api/public."""
import hashlib
import hmac
import json
import os
import re
import shutil
import threading
import time
from pathlib import Path
from urllib.parse import quote, urlparse

import sqlalchemy as sa
import uvicorn
from fastapi import Body, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response

from . import admin as admins
from . import account, load
from . import (accounts, ai, alerts, auth, config, creators, ctx, db, jobs, live, media, posting,
               profiles, render, safe, transcribe, usage)

from . import tools as _tools  # noqa: E402


def _quiet(fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001 - said again, in plain words, when a video needs it
        print(f"  {e}", flush=True)


app = FastAPI(title="ClipFlow", docs_url=None, redoc_url=None, openapi_url=None)
WEB = config.ROOT / "web"
OPEN = ("/api/auth/", "/pub/", "/api/public", "/auth/google/", "/auth/verify", "/brand/", "/assets/", "/healthz", "/favicon.ico", "/robots.txt", "/sitemap.xml", "/api/sfx/")
PAGES = {"/": "landing.html", "/login": "auth.html", "/signup": "auth.html", "/reset": "reset.html",
         "/privacy": "legal.html", "/terms": "legal.html", "/acceptable-use": "legal.html"}
VIDEO_TYPES = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".ts", ".flv"}
CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src 'self' https://fonts.gstatic.com; img-src 'self' data: blob: https:; media-src 'self' blob:; connect-src 'self'; "
       "frame-src https://player.twitch.tv https://www.youtube-nocookie.com https://player.kick.com; "
       "frame-ancestors 'none'; base-uri 'self'; form-action 'self' https://accounts.google.com")


BOOT = f"{int(time.time()) % 100000:x}"     # part of every sync token, so pages reload their data after a restart


@app.on_event("startup")
async def _more_threads():
    import anyio.to_thread
    anyio.to_thread.current_default_thread_limiter().total_tokens = int(config.env("CLIPFLOW_REQUEST_THREADS", "64"))


@app.on_event("startup")
def _startup():
    db.init()
    for f in (config.TMP_DIR / "uploads").glob("*"):      # uploads cut short by a restart
        try:
            f.unlink()
        except OSError:
            pass
    render.install_fonts()
    if _tools.missing():
        print("\n  " + _tools.HELP + "\n", flush=True)
    if not transcribe.REMOTE and config.env("CLIPFLOW_FETCH_MODEL", "1") != "0":     # the speech model: fetched now, in the background, if it was never downloaded
        from . import fetch_model
        threading.Thread(target=lambda: _quiet(fetch_model.ensure), daemon=True).start()
    jobs.start()
    live.start()
    posting.start()
    from . import updates
    updates.start()                  # looks for a newer ClipFlow every minute, in the background


# ================================================================ the gate: who is asking, and are they allowed
class Gate:
    """Runs before every request: finds the signed-in user, blocks what needs sign-in, blocks cross-site form
    posts, caps upload size and adds security headers."""

    def __init__(self, app):
        self.inner = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.inner(scope, receive, send)
        req = Request(scope)
        path, method = scope["path"], scope["method"]

        async def deny(status, msg, redirect=None):
            no_keep = {"Cache-Control": "private, no-store"}      # never kept by a browser or CDN
            resp = RedirectResponse(redirect, 303, headers=no_keep) if redirect else JSONResponse({"detail": msg}, status, headers=no_keep)
            await resp(scope, receive, send)

        if method not in ("GET", "HEAD", "OPTIONS"):
            if not _from_here(req):
                return await deny(403, "Cross-site requests are not allowed.")
            # Only the upload may be big. Everything else is a small form, and is cut off at 256 KB whatever its
            # headers claim, so nobody can fill the server's memory by posting junk (signed in or not).
            piece = method == "PUT" and path.startswith("/api/upload/")
            cap = ((min(config.MAX_UPLOAD_MB, config.UPLOAD_PART_MB) if piece else config.MAX_UPLOAD_MB) + 8) * 1024 * 1024 \
                if path == "/api/upload" or piece else 256 * 1024
            try:
                if int(req.headers.get("content-length") or 0) > cap:
                    return await deny(413, f"That file is too big. The limit is {config.MAX_UPLOAD_MB} MB." if path == "/api/upload" else "That request is too large.")
            except ValueError:
                return await deny(400, "Bad request.")
            seen, inner_receive = 0, receive

            async def receive():
                nonlocal seen
                m = await inner_receive()
                if m["type"] == "http.request":
                    seen += len(m.get("body", b""))
                    if seen > cap:
                        raise HTTPException(413, "That request is too large.")
                return m

        is_open = path in PAGES or any(path.startswith(p) for p in OPEN)
        admin_area = path == "/admin" or path.startswith(("/admin/", "/api/admin/"))
        if config.ACCOUNTS:
            cookie = req.cookies.get(auth.COOKIE, "")
            user = auth._sess.get(auth._h(cookie)) if cookie and not admin_area else None      # remembered: no database, no thread hop
            user = user[1] if user and time.time() - user[0] < auth.SESS_FOR else (
                await run_in_threadpool(auth.user_for, cookie, admin_area) if cookie else None)
        else:
            # No sign-in: whoever opens the page is the owner. Because nothing else stands in the way, the page
            # must have been asked for by its real address (a number, "localhost", or the address in settings),
            # so another website cannot reach it through a made-up name that points at this machine.
            if not _own_address(req.headers.get("host", "")):
                return await deny(403, "Open ClipFlow by its own address.")
            if path == "/" or path == "/reset" or path.startswith("/auth/"):
                return await deny(303, "", redirect="/app")
            if path.startswith("/api/auth/") and path != "/api/auth/me":
                return await deny(404, "Not Found")
            user = auth._local or await run_in_threadpool(auth.local_user)
        if admin_area:
            # The admin area does not exist for anyone else: same "not found" whether signed out or a normal user.
            if not user or not user.is_admin:
                return await deny(404, "Not Found")
            if method not in ("GET", "HEAD"):
                # changes must come from our own pages: the browser has to say so, and it has to match
                if not _from_here(req, must_say=True):
                    return await deny(403, "Cross-site requests are not allowed.")
        if not user and not is_open:
            if path == "/app" or path.startswith("/app/"):
                return await deny(401, "", redirect="/login")
            return await deny(401, "Please sign in.")
        if user and path in ("/login", "/signup"):
            return await deny(303, "", redirect="/app")
        scope.setdefault("state", {})["user"] = user
        if user and path in ("/api/upload", "/api/upload/start") and method == "POST":
            # decided before a single byte of the file is accepted: verified, has a free slot, has disk space
            def allowed():
                with ctx.as_user(user.id):
                    _need_verified(); _job_slots(); _quota()                     # noqa: E702
            try:
                await run_in_threadpool(allowed)
            except HTTPException as e:
                return await deny(e.status_code, e.detail)
        if user and path.startswith("/api/") and not auth.seen_recently(user.id):
            await run_in_threadpool(auth.touch, user.id)

        unchanged = False

        async def send_with_headers(message):
            nonlocal unchanged
            if unchanged:                       # the browser's copy is current: send no body at all
                if message["type"] == "http.response.body" and not message.get("more_body"):
                    await send({"type": "http.response.body", "body": b""})
                return
            if message["type"] == "http.response.start":
                h = message.setdefault("headers", [])
                if method == "GET" and message.get("status") == 200:
                    tag = next((v.decode("latin-1") for k, v in h if k.lower() == b"etag"), "")
                    have = req.headers.get("if-none-match", "")
                    if tag and have and tag.removeprefix("W/") in [x.strip().removeprefix("W/") for x in have.split(",")]:
                        unchanged = True
                        message["status"] = 304
                        h[:] = [(k, v) for k, v in h if k.lower() not in (b"content-length", b"content-type", b"content-encoding")]
                h += [(b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY"),
                      (b"referrer-policy", b"strict-origin-when-cross-origin"), (b"content-security-policy", CSP.encode()),
                      (b"permissions-policy", b"camera=(), microphone=(), geolocation=()")]
                if config.HTTPS:
                    h.append((b"strict-transport-security", b"max-age=31536000; includeSubDomains"))
                if path.startswith("/api/"):
                    h.append((b"cache-control", b"no-store"))
                elif message.get("status", 200) >= 300 and not any(k.lower() == b"cache-control" for k, _ in h):
                    # redirects and errors are never kept by a CDN: a "not found" for a clip that is still being
                    # made, or a sign-in redirect, must not be shown to anyone later
                    h.append((b"cache-control", b"private, no-store"))
                if path.startswith(("/app", "/admin", "/api/", "/auth/", "/reset", "/media/")):
                    h.append((b"x-robots-tag", b"noindex, nofollow"))
            await send(message)

        token = ctx._uid.set(user.id if user else None)
        try:
            if user and path == "/api/sync" and method == "GET":
                # By far the most common request. When nothing of this user's changed it is answered right here:
                # no worker thread, no database, no disk. Anything else falls through to the normal route.
                quick = _sync_unchanged(req.query_params.get("v", ""))
                if quick is not None:
                    return await JSONResponse(quick)(scope, receive, send_with_headers)
            await self.inner(scope, receive, send_with_headers)
        finally:
            ctx._uid.reset(token)


app.add_middleware(Gate)


class Compress:
    """gzip for text responses. Videos and images are already compressed and need byte ranges, so they pass through."""
    def __init__(self, app):
        from starlette.middleware.gzip import GZipMiddleware
        self.plain, self.gzip = app, GZipMiddleware(app, minimum_size=800, compresslevel=6)

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "") if scope["type"] == "http" else ""
        media = path.startswith(("/media/", "/api/upload")) or path.endswith((".mp4", ".jpg", ".png", ".webp", ".ico"))
        await (self.plain if scope["type"] != "http" or media else self.gzip)(scope, receive, send)


app.add_middleware(Compress)


# Cloudflare's published address ranges (cloudflare.com/ips). CLIPFLOW_CDN_RANGES replaces them if they ever change.
_CDN_RANGES = None


def _from_cdn(addr: str) -> bool:
    global _CDN_RANGES
    import ipaddress
    if _CDN_RANGES is None:
        ranges = config.env("CLIPFLOW_CDN_RANGES") or (
            "173.245.48.0/20 103.21.244.0/22 103.22.200.0/22 103.31.4.0/22 141.101.64.0/18 108.162.192.0/18 "
            "190.93.240.0/20 188.114.96.0/20 197.234.240.0/22 198.41.128.0/17 162.158.0.0/15 104.16.0.0/13 "
            "104.24.0.0/14 172.64.0.0/13 131.0.72.0/22 2400:cb00::/32 2606:4700::/32 2803:f800::/32 2405:b500::/32 "
            "2405:8100::/32 2a06:98c0::/29 2c0f:f248::/32")
        _CDN_RANGES = [ipaddress.ip_network(r) for r in ranges.replace(",", " ").split()]
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return False
    return any(ip in n for n in _CDN_RANGES)


def _ip(request: Request) -> str:
    """The visitor's address, used for rate limits. The connection's own address, or the one the proxy in front
    reports (CLIPFLOW_TRUST_PROXY). If that connection comes from the CDN, the CDN's header names the real visitor
    (CLIPFLOW_CLIENT_IP_HEADER). The header is believed only when the CDN really sent the request, so nobody can
    pick their own address by sending it themselves."""
    fwd = request.headers.get("x-forwarded-for", "")
    peer = (fwd.split(",")[0].strip() if fwd and config.env("CLIPFLOW_TRUST_PROXY") else "") or (request.client.host if request.client else "")
    named = config.env("CLIPFLOW_CLIENT_IP_HEADER")
    if named and request.headers.get(named) and _from_cdn(peer):
        return request.headers[named].split(",")[0].strip()[:64]
    return peer


def _from_here(req, must_say=False) -> bool:
    """Did this change come from ClipFlow's own page, and not from another website?

    The browser's own answer is trusted first: it marks every request "same-origin" or not, and a web page cannot
    fake that mark. Comparing the page's address with the address the request arrived at is only the fallback,
    because that comparison goes wrong when something in between rewrites either of them (a proxy, an antivirus
    web shield, a browser extension), which made every save fail with "Cross-site requests are not allowed"."""
    if (req.headers.get("sec-fetch-site") or "").lower() == "same-origin":
        return True
    origin = (req.headers.get("origin") or "").rstrip("/").lower()
    if not origin:
        return not must_say
    return urlparse(origin).netloc == (req.headers.get("host") or "").lower() or origin == config.PUBLIC_URL.lower()


def _own_address(host: str) -> bool:
    """Is this the address ClipFlow is really reached by? A number (127.0.0.1, 192.168.1.20), "localhost", or the
    host in CLIPFLOW_PUBLIC_URL."""
    import ipaddress
    name = host.strip().lower()
    name = name[1:name.index("]")] if name.startswith("[") and "]" in name else name.rsplit(":", 1)[0] if ":" in name else name
    if name in ("localhost", urlparse(config.PUBLIC_URL).hostname or "") or name.endswith(".localhost"):
        return True
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return False


def _me(request: Request):
    return request.state.user


def _admin(request: Request):
    """The signed-in admin, read from the database for this very request. Anyone else gets "not found"."""
    u = getattr(request.state, "user", None)
    if not u or not u.is_admin or u.disabled:
        raise HTTPException(404)
    return u


def _need_verified():
    if not auth.is_verified(ctx.uid()):
        raise HTTPException(403, "Confirm your email first. We sent you a link when you signed up; you can send a new one from the banner at the top.")


# ================================================================ pages
def _page(name, shared=False):
    """A page. The browser keeps its copy and asks each time whether it has changed; when it has not, the answer
    is a few bytes ("not modified") instead of the whole page again. Signed-in pages are never kept by anything
    in between (a proxy or CDN), only by the person's own browser."""
    return FileResponse(WEB / name, headers={"Cache-Control": ("public" if shared else "private") + ", no-cache"})


_LANDING: dict = {}


@app.get("/")
def landing():
    f = WEB / "landing.html"
    m = f.stat().st_mtime
    if _LANDING.get("m") != m:
        html = f.read_text(encoding="utf-8").replace("{{SITE}}", config.PUBLIC_URL)
        _LANDING.update(m=m, html=html, etag='"' + hashlib.md5(html.encode()).hexdigest() + '"')
    # no-cache so branding changes take effect immediately
    return HTMLResponse(_LANDING["html"], headers={"Cache-Control": "no-cache, must-revalidate",
                                                   "ETag": _LANDING["etag"]})


@app.get("/robots.txt")
def robots():
    return Response("User-agent: *\nAllow: /\nDisallow: /app\nDisallow: /api/\nDisallow: /auth/\nDisallow: /reset\nDisallow: /media/\n"
                    f"\nSitemap: {config.PUBLIC_URL}/sitemap.xml\n", media_type="text/plain",
                    headers={"Cache-Control": "public, max-age=86400"})


@app.get("/sitemap.xml")
def sitemap():
    day = time.strftime("%Y-%m-%d")
    pages = [("/", "1.0", "weekly"), ("/signup", "0.8", "monthly"), ("/login", "0.4", "monthly"), ("/terms", "0.3", "yearly"),
             ("/privacy", "0.3", "yearly"), ("/acceptable-use", "0.2", "yearly")]
    body = "".join(f"<url><loc>{config.PUBLIC_URL}{u}</loc><lastmod>{day}</lastmod><changefreq>{c}</changefreq>"
                   f"<priority>{p}</priority></url>" for u, p, c in pages)
    return Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    + body + "</urlset>", media_type="application/xml", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/login")
@app.get("/signup")
def auth_page():
    return _page("auth.html", shared=True)


@app.get("/reset")
def reset_page():
    return _page("reset.html", shared=True)


LEGAL = {
    "privacy": ("Privacy Policy", "How ClipFlow collects, uses and protects your data, including Google user data, cookies and your privacy rights."),
    "terms": ("Terms of Service", "The terms for using ClipFlow, the AI clipping tool for streams and videos: accounts, availability and liability."),
    "acceptable-use": ("Acceptable Use Policy", "What you may and may not do with ClipFlow, the AI stream clipping tool."),
}


@app.get("/privacy")
@app.get("/terms")
@app.get("/acceptable-use")
def legal_page(request: Request):
    """Public, so Google's app review (and anyone) can read them. Business name, law and contact come from settings."""
    import html as _h
    page = request.url.path.strip("/")
    title, desc = LEGAL[page]
    contact = config.CONTACT_EMAIL
    who = (f'<a href="mailto:{_h.escape(contact)}">{_h.escape(contact)}</a>' if contact
           else "the contact details on our website")
    name = _h.escape(config.LEGAL_NAME or "ClipFlow")
    law = (f"the laws of {_h.escape(config.LEGAL_COUNTRY)}" if config.LEGAL_COUNTRY
           else "the laws of the country where ClipFlow's operator is established")
    out = (_LEGAL_HTML or (WEB / "legal.html").read_text(encoding="utf-8"))
    for k, v in {"{{CONTACT}}": who, "{{PAGE}}": page, "{{PAGE_PATH}}": page, "{{SITE}}": _h.escape(config.PUBLIC_URL),
                 "{{NAME}}": name, "{{LAW}}": law, "{{TITLE}}": title, "{{DESC}}": desc}.items():
        out = out.replace(k, v)
    return HTMLResponse(out, headers={"Cache-Control": "public, max-age=3600"})


_LEGAL_HTML = ""


@app.get("/app")
@app.get("/app/{rest:path}")
def app_page(rest: str = ""):
    """Every app address (/app/videos, /app/creators/<id>/setup ...) is the same page; it shows the right view."""
    return _page("index.html")


@app.get("/admin")
@app.get("/admin/{rest:path}")
def admin_page(request: Request, rest: str = ""):
    _admin(request)
    return _page("admin.html")


@app.get("/healthz")
def healthz():
    with db.engine.connect() as c:
        c.execute(sa.text("select 1"))
    return {"ok": True}


@app.get("/brand/{name}")
def brand(name: str):
    if not re.fullmatch(r"[\w\-]+\.(svg|png|ico|webp|jpg|mp4)", name) or not (WEB / "brand" / name).is_file():
        raise HTTPException(404)
    return FileResponse(WEB / "brand" / name, headers={"Cache-Control": "no-cache, must-revalidate"})


@app.get("/assets/{name}")
def asset(name: str):
    if not re.fullmatch(r"[\w\-]+\.js", name) or not (WEB / name).is_file():
        raise HTTPException(404)
    return FileResponse(WEB / name, media_type="text/javascript", headers={"Cache-Control": "no-cache, must-revalidate"})


@app.get("/favicon.ico")
def favicon():
    return FileResponse(WEB / "brand" / "favicon.ico", media_type="image/x-icon", headers={"Cache-Control": "no-cache, must-revalidate"})


# ================================================================ sign up, sign in, sign out
@app.get("/api/public")
def public_config():
    from . import mailer
    return {"google": auth.google_ready(), "mail": mailer.ready(), "verify_email": config.VERIFY_EMAIL}


def _signed_in(request: Request, user, first: bool, redirect=None):
    token = auth.start_session(user.id, _ip(request), request.headers.get("user-agent", ""))
    resp = RedirectResponse(redirect, 303) if redirect else JSONResponse({"user": auth.public(user)})
    resp.set_cookie(**auth.cookie_args(token))
    return resp


@app.post("/api/auth/signup")
def signup(request: Request, body: dict = Body(...)):
    try:
        auth.throttle("signup:" + _ip(request), 8, 3600)
        user, first = auth.signup(str(body.get("email", "")), str(body.get("password", "")), str(body.get("name", "")))
    except auth.AuthError as e:
        raise HTTPException(400, str(e))
    if not auth.is_verified(user.id):
        auth.send_verify(user)
    return _signed_in(request, user, first)


@app.post("/api/auth/resend-verification")
def resend_verification(request: Request):
    u = _me(request)
    if not u:
        raise HTTPException(401, "Please sign in.")
    if auth.is_verified(u.id):
        return {"verified": True}
    try:
        auth.throttle("verify:" + u.id, 3, 900)
    except auth.AuthError:
        raise HTTPException(429, "We've sent a few already. Check your spam folder, or try again in 15 minutes.")
    from . import mailer
    return {"sent": auth.send_verify(u), "mail_ready": mailer.ready()}


@app.get("/auth/verify")
def verify_email(request: Request, t: str = ""):
    try:
        auth.verify_link(t)
    except auth.AuthError as e:
        return RedirectResponse("/app?verify_error=" + quote(str(e)), status_code=303)
    return RedirectResponse("/app?verified=1", status_code=303)


@app.post("/api/auth/forgot")
def forgot_password(request: Request, body: dict = Body(...)):
    email = str(body.get("email", "")).strip().lower()
    try:
        auth.throttle("forgot-ip:" + _ip(request), 10, 3600)
        auth.throttle("forgot:" + email, 3, 3600)
    except auth.AuthError as e:
        raise HTTPException(429, str(e))
    auth.forgot(email)
    return {"ok": True}   # the same answer whether or not the account exists


@app.post("/api/auth/reset")
def reset_password(request: Request, body: dict = Body(...)):
    try:
        auth.throttle("reset-ip:" + _ip(request), 20, 3600)
        user = auth.reset_password(str(body.get("token", "")), str(body.get("password", "")))
    except auth.AuthError as e:
        raise HTTPException(400, str(e))
    return _signed_in(request, user, False)


@app.post("/api/auth/login")
def login(request: Request, body: dict = Body(...)):
    email = str(body.get("email", ""))
    try:
        auth.throttle("login-ip:" + _ip(request), 30, 600)
        auth.throttle(f"login:{email.strip().lower()[:254]}:{_ip(request)}", 8, 600)
        auth.throttle("login:" + email.strip().lower()[:254], 60, 600)
        user = auth.login(email, str(body.get("password", "")))
    except auth.AuthError as e:
        raise HTTPException(400, str(e))
    return _signed_in(request, user, False)


@app.post("/api/auth/logout")
def logout(request: Request):
    auth.end_session(request.cookies.get(auth.COOKIE, ""))
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(auth.COOKIE, path="/")
    return resp


@app.get("/api/auth/me")
def me(request: Request):
    return {"user": auth.public(_me(request)) if _me(request) else None}


@app.post("/api/auth/password")
def change_password(request: Request, body: dict = Body(...)):
    if not _me(request):
        raise HTTPException(401, "Please sign in.")
    try:
        auth.throttle("pw:" + _me(request).id, 6, 600)
        auth.change_password(_me(request).id, str(body.get("current", "")), str(body.get("new", "")),
                             keep_token=request.cookies.get(auth.COOKIE, ""))
    except auth.AuthError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.get("/auth/google/start")
def google_start(next: str = "/app"):
    if not auth.google_ready():
        raise HTTPException(404)
    url, state = auth.google_url(next)
    resp = RedirectResponse(url)
    # the sign-in can only be finished by the browser that started it
    resp.set_cookie("g_state", state, max_age=900, httponly=True, samesite="lax", secure=config.HTTPS, path="/auth/google")
    return resp


@app.get("/auth/google/callback")
def google_callback(request: Request, code: str = "", state: str = "", error: str = ""):
    if error or not code or not state or not hmac.compare_digest(request.cookies.get("g_state", ""), state):
        return RedirectResponse("/login?error=google", 303)
    try:
        auth.throttle("google:" + _ip(request), 30, 600)
        user, first, nxt = auth.google_finish(code, state)
    except auth.AuthError:
        return RedirectResponse("/login?error=google", 303)
    return _signed_in(request, user, first, redirect=nxt)


# ================================================================ app status
@app.get("/api/status")
def status(request: Request):
    from . import notices
    from . import updates
    me_ = _me(request)
    return {"user": auth.public(me_), "update": updates.latest() if me_.is_admin else None, "accounts": config.ACCOUNTS, "disk_full": load.disk_full(), "no_ffmpeg": bool(_tools.missing()), "links": {"repo": config.REPO_URL, "follow": config.FOLLOW_URL}, "ai": usage.brief(), "unread": notices.unread(),
            "tour": not accounts.settings()["tour_done"],
            "youtube": accounts.youtube_ready(), "connect": {p: accounts.can_connect(p) for p in accounts.PLATFORM_NAMES}, "max_upload_mb": config.MAX_UPLOAD_MB, "upload_part_mb": config.UPLOAD_PART_MB, "max_batch": config.MAX_ACTIVE_JOBS_PER_USER,
            "styles": {k: v["label"] for k, v in render.STYLES.items()}, "layouts": render.LAYOUTS}


# ================================================================ videos
def _job_or_404(jid: str):
    job = jobs.get(jid) if re.fullmatch(r"[\w\-]{8,60}", jid) else None
    if not job:
        raise HTTPException(404, "No such video")
    return job


def _job_slots():
    from . import tools
    if tools.missing():
        raise HTTPException(503, tools.HELP)
    if jobs.busy_count() >= config.MAX_ACTIVE_JOBS_PER_USER:
        raise HTTPException(429, f"You already have {config.MAX_ACTIVE_JOBS_PER_USER} videos in progress. Wait for one to finish.")


_create_lock = threading.Lock()      # "do I have a free slot?" and "take it" happen together, so bursts cannot slip past the limit
_lookups = threading.BoundedSemaphore(8)   # link and channel previews running at once, whole server
_disk: dict = {}


def _quota():
    """Each account has a fixed amount of disk space. Measured at most once a minute."""
    if load.disk_full():
        from . import storage
        raise HTTPException(507, storage.full_message())
    uid = ctx.uid()
    got = _disk.get(uid)
    if not got or time.time() - got[0] > 60:
        total = 0
        for root, _dirs, files in os.walk(config.user_dir(uid)):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass
        got = _disk[uid] = (time.time(), total)
    if got[1] > config.MAX_USER_GB * 1e9:
        raise HTTPException(507, "Your storage is full. Delete some older videos to make room.")


def _throttle(key, limit, window, msg="Too many requests at once. Wait a moment."):
    try:
        auth.throttle(key, limit, window)
    except auth.AuthError:
        raise HTTPException(429, msg)


def _lookup(fn, *a):
    """Run a preview lookup, unless the server is already doing as many as it should."""
    if not _lookups.acquire(blocking=False):
        raise HTTPException(429, "Lots of people are looking things up right now. Try again in a few seconds.")
    try:
        return fn(*a)
    finally:
        _lookups.release()


def _creator_rows():
    out = []
    for c in creators.all_creators():
        if profiles.needs_refresh(c):
            profiles.refresh(c["id"])
        s = live.active_for(c["id"])
        out.append({**c, "live_job": s.job["id"] if s else None, "log": creators.read_log(c["id"], 30)})
    return out


def _sync_token() -> str:
    return f"{BOOT}.{ctx.version()}.{jobs.queue_epoch() if jobs.busy_count() else 0}"


def _sync_unchanged(v: str):
    """{"v": token} if the page is up to date and this user's creators are already in memory, else None."""
    mine = creators._mem.get(ctx.uid())
    if mine is None or not v or v != _sync_token():
        return None
    for c in list(mine.values()):                      # still keep live status fresh while the page is open
        if profiles.needs_refresh(c):
            profiles.refresh(c["id"])
    return {"v": v}


@app.get("/api/sync")
def sync(v: str = ""):
    """What the page asks every couple of seconds. It sends the token it got last time; when nothing of this
    user's has changed, the answer is just that token: no files read, nothing built."""
    token = _sync_token()
    if v == token:
        return _sync_unchanged(v) or {"v": token}
    from . import notices
    return {"v": token, "jobs": [jobs.public(j) for j in jobs.list_jobs()], "creators": _creator_rows(),
            "accounts": accounts.list_accounts(), "ai": usage.brief(), "unread": notices.unread()}


@app.get("/api/jobs")
def list_jobs():
    return [jobs.public(j) for j in jobs.list_jobs()]


@app.get("/api/jobs/{jid}")
def get_job(jid: str):
    return jobs.public(_job_or_404(jid))


@app.get("/api/preview")
def link_preview(request: Request, url: str = ""):
    url = url.strip()[:500]
    if not media.site_allowed(url):
        raise HTTPException(400, "Paste a full link to a YouTube, Twitch or Kick video.")
    try:
        auth.throttle(f"preview:{_me(request).id}", 12, 60)
    except auth.AuthError:
        raise HTTPException(429, "Too many links at once. Wait a moment.")
    try:
        return _lookup(media.preview, url)
    except media.YouTubeBlocked as e:
        raise HTTPException(503, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(422, str(e) or "Couldn't open that video. Check the link is public and complete.")


@app.post("/api/jobs")
def create_from_link(body: dict = Body(...)):
    _need_verified()
    _quota()
    _throttle("newjob:" + ctx.uid(), 30, 600)
    url = str(body.get("url", "")).strip()[:500]
    if not media.site_allowed(url):
        raise HTTPException(400, "Paste a full link to a YouTube, Twitch or Kick video.")
    try:
        media.check_youtube(url)          # YouTube is refusing us right now: say so, rather than queue a job that fails
    except media.YouTubeBlocked as e:
        raise HTTPException(503, str(e))
    creator = str(body.get("creator") or "") or None
    if creator and not creators.get(creator):
        raise HTTPException(404, "No such creator")
    try:
        with _create_lock:
            _job_slots()
            job = jobs.create({"type": "url", "url": url, "name": url}, body.get("options") or {}, creator=creator)
    except (ValueError, TypeError) as e:
        raise HTTPException(400, str(e) if isinstance(e, ValueError) else "Those options aren't valid.")
    seen = media._PREVIEWS.get(url)  # already looked up while the user was typing: show it straight away
    if seen:
        job.update(title=seen["title"], uploader=seen["uploader"], duration=seen["duration"])
        if media.save_thumb(jobs.job_dir(job["id"]), url=url):
            job["thumb"] = True
        jobs.save(job)
    return jobs.public(job)


@app.post("/api/upload")
def create_from_file(file: UploadFile = File(...), options: str = Form("{}"), creator: str = Form("")):
    _need_verified()
    _job_slots()
    name = re.sub(r"[^\w.\- ]", "_", Path(file.filename or "video.mp4").name)[:120]
    ext = Path(name).suffix.lower()
    if ext not in VIDEO_TYPES:
        raise HTTPException(400, "Upload a video file (mp4, mov, mkv or webm).")
    if creator and not creators.get(creator):
        raise HTTPException(404, "No such creator")
    try:
        opts = json.loads(options)
        opts = opts if isinstance(opts, dict) else {}
    except ValueError:
        opts = {}
    updir = config.TMP_DIR / "uploads"
    updir.mkdir(exist_ok=True)
    tmp = updir / f"{os.urandom(8).hex()}{ext}"
    limit, size = config.MAX_UPLOAD_MB * 1024 * 1024, 0
    try:
        with tmp.open("wb") as f:
            while chunk := file.file.read(4 * 1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413, f"That file is too big. The limit is {config.MAX_UPLOAD_MB} MB.")
                f.write(chunk)
        try:
            with _create_lock:
                _job_slots()
                job = jobs.create({"type": "file", "path": str(tmp), "name": name}, opts, enqueue=False, creator=creator or None)
        except (ValueError, TypeError):
            raise HTTPException(400, "Those options aren't valid.")
        _disk.pop(ctx.uid(), None)
        dest = jobs.job_dir(job["id"]) / ("source" + ext)
        shutil.move(str(tmp), dest)
    finally:
        tmp.unlink(missing_ok=True)
    job["source"]["path"] = str(dest)
    jobs.enqueue(job)
    return jobs.public(job)


# ---------------------------------------------------------------- big files, sent in pieces
# The page cuts a large file into pieces, sends each one, and asks for them to be joined. Each piece is small enough
# for anything standing in front of the app. Nothing is trusted from the page: the sizes are fixed when the upload
# starts, every piece must be exactly its size, and only the account that started an upload can add to it.
_UP_ID = re.compile(r"[0-9a-f]{24}")
_up_lock = threading.Lock()


def _up_root() -> Path:
    d = config.TMP_DIR / "uploads"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _up_sweep():
    """Forget uploads that were started and never finished (after six hours)."""
    for d in _up_root().glob("up-*"):
        try:
            if d.is_dir() and time.time() - d.stat().st_mtime > 6 * 3600:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


def _up_get(upid: str) -> dict:
    """The upload, only if it belongs to whoever is asking."""
    if not _UP_ID.fullmatch(upid or ""):
        raise HTTPException(404, "No such upload")
    try:
        meta = json.loads((_up_root() / f"up-{upid}" / "meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise HTTPException(404, "This upload has expired. Start it again.")
    if meta.get("user") != ctx.uid():
        raise HTTPException(404, "No such upload")
    return meta


@app.post("/api/upload/start")
def upload_start(body: dict = Body(...)):
    _need_verified()
    _job_slots()
    _quota()
    _throttle("upstart:" + ctx.uid(), 30, 600)
    name = re.sub(r"[^\w.\- ]", "_", Path(str(body.get("name") or "video.mp4")).name)[:120]
    ext = Path(name).suffix.lower()
    if ext not in VIDEO_TYPES:
        raise HTTPException(400, "Upload a video file (mp4, mov, mkv or webm).")
    size = body.get("size")
    if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
        raise HTTPException(400, "Bad file size.")
    if size > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"That file is too big. The limit is {config.MAX_UPLOAD_MB} MB.")
    if _disk.get(ctx.uid(), (0, 0))[1] + size > config.MAX_USER_GB * 1e9:
        raise HTTPException(507, "There isn't room for this file in your storage. Delete some older videos to make room.")
    creator = str(body.get("creator") or "")
    if creator and not creators.get(creator):
        raise HTTPException(404, "No such creator")
    opts = body.get("options") if isinstance(body.get("options"), dict) else {}
    try:
        jobs.clean_options(opts)                 # refused now rather than after the whole file has been sent
    except (ValueError, TypeError):
        raise HTTPException(400, "Those options aren't valid.")
    _up_sweep()
    mine = 0
    for d in _up_root().glob("up-*"):
        try:
            mine += json.loads((d / "meta.json").read_text(encoding="utf-8")).get("user") == ctx.uid()
        except (OSError, ValueError):
            pass
    if mine >= config.MAX_ACTIVE_JOBS_PER_USER:
        raise HTTPException(429, f"You already have {mine} uploads in progress. Let one finish first.")
    part = config.UPLOAD_PART_MB * 1024 * 1024
    upid = os.urandom(12).hex()
    d = _up_root() / f"up-{upid}"
    d.mkdir()
    meta = {"user": ctx.uid(), "name": name, "ext": ext, "size": size, "part": part, "parts": -(-size // part),
            "options": opts, "creator": creator, "t": time.time()}
    (d / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return {"id": upid, "part": part, "parts": meta["parts"]}


@app.put("/api/upload/{upid}/{n}")
async def upload_part(request: Request, upid: str, n: int):
    meta = await run_in_threadpool(_up_get, upid)
    if not 0 <= n < meta["parts"]:
        raise HTTPException(400, "No such piece.")
    want = meta["part"] if n < meta["parts"] - 1 else meta["size"] - meta["part"] * (meta["parts"] - 1)
    d = _up_root() / f"up-{upid}"
    tmp = d / f"{n:05d}.{os.urandom(4).hex()}.tmp"
    got = 0
    try:
        with tmp.open("wb") as f:
            async for chunk in request.stream():
                got += len(chunk)
                if got > want:
                    raise HTTPException(400, "That piece is the wrong size.")
                await run_in_threadpool(f.write, chunk)
        if got != want:
            raise HTTPException(400, "That piece is the wrong size.")
        tmp.replace(d / f"{n:05d}.part")           # sending a piece again simply replaces it
    finally:
        tmp.unlink(missing_ok=True)
    return {"ok": True, "n": n}


@app.post("/api/upload/{upid}/finish")
def upload_finish(upid: str):
    meta = _up_get(upid)
    _need_verified()
    d = _up_root() / f"up-{upid}"
    with _up_lock:                                    # two "finish" calls for one upload make one video, not two
        if not (d / "meta.json").is_file():
            raise HTTPException(404, "This upload has expired. Start it again.")
        parts = [d / f"{i:05d}.part" for i in range(meta["parts"])]
        missing = [i for i, p in enumerate(parts) if not p.is_file()]
        if missing:
            raise HTTPException(409, f"Piece {missing[0] + 1} of {meta['parts']} has not arrived yet.")
        if sum(p.stat().st_size for p in parts) != meta["size"]:
            raise HTTPException(400, "The pieces do not add up to the file.")
        try:
            with _create_lock:
                _job_slots()
                job = jobs.create({"type": "file", "path": "", "name": meta["name"]}, meta["options"], enqueue=False,
                                  creator=meta["creator"] or None)
        except (ValueError, TypeError):
            raise HTTPException(400, "Those options aren't valid.")
        dest = jobs.job_dir(job["id"]) / ("source" + meta["ext"])
        try:
            with dest.open("wb") as out:
                for p in parts:
                    with p.open("rb") as src:
                        shutil.copyfileobj(src, out, 4 * 1024 * 1024)
        except OSError:
            jobs.delete(job["id"])
            raise HTTPException(507, "There wasn't room to save this file. Delete some older videos and try again.")
        shutil.rmtree(d, ignore_errors=True)
    _disk.pop(ctx.uid(), None)
    job["source"]["path"] = str(dest)
    jobs.enqueue(job)
    return jobs.public(job)


@app.delete("/api/upload/{upid}")
def upload_cancel(upid: str):
    _up_get(upid)
    shutil.rmtree(_up_root() / f"up-{upid}", ignore_errors=True)
    return {"ok": True}


@app.post("/api/jobs/{jid}/clips/{cid}/render")
def rerender(jid: str, cid: str, body: dict = Body(...)):
    job = _job_or_404(jid)
    clip = next((c for c in job["clips"] if c["id"] == cid), None)
    if not clip:
        raise HTTPException(404, "No such clip")
    if job["status"] in ("queued", "running") or clip.get("status") in ("queued", "rendering"):
        raise HTTPException(409, "This clip is still being made. Try again when it has finished.")
    _throttle("render:" + ctx.uid(), 20, 600, "That's a lot of re-makes in a short time. Wait a few minutes.")
    try:
        jobs.request_render(jid, cid, body)
    except (ValueError, TypeError) as e:
        raise HTTPException(400, str(e))
    return jobs.public(job)


@app.post("/api/jobs/{jid}/clips/{cid}/metadata")
@app.get("/api/jobs/{jid}/clips/{cid}/metadata")
def get_or_generate_clip_metadata(jid: str, cid: str, body: dict = Body(None)):
    job = _job_or_404(jid)
    clip = next((c for c in job["clips"] if c["id"] == cid), None)
    if not clip:
        raise HTTPException(404, "No such clip")
    from . import metadata
    custom_creator = (body or {}).get("creator") if body else None
    custom_tags = (body or {}).get("custom_tags") or (body or {}).get("tags") if body else None
    meta = metadata.build_creator_metadata(job, clip, creator=custom_creator, custom_tags=custom_tags)
    if body and body.get("save"):
        clip["title"] = meta["title"]
        clip["description"] = meta["description"]
        clip["hashtags"] = meta["hashtags"]
        clip["youtube_metadata"] = meta
        jobs.save(job)
    return {"ok": True, "metadata": meta}


@app.get("/api/music/providers")
def get_music_providers():
    from .music_providers import manager, CATEGORY_LABELS
    return {
        "providers": manager.get_provider_status(),
        "categories": CATEGORY_LABELS,
    }


@app.get("/api/jobs/{jid}/clips/{cid}/recommend_music")
def recommend_clip_music(jid: str, cid: str):
    job = _job_or_404(jid)
    clip = next((c for c in job["clips"] if c["id"] == cid), None)
    if not clip:
        raise HTTPException(404, "No such clip")
    from .music_intel import engine
    dur = float(clip.get("end", 30.0) - clip.get("start", 0.0))
    words = clip.get("fixed_words") or []
    rec = engine.recommend_soundtracks(
        words=words,
        duration=max(2.0, dur),
        title=clip.get("title") or job.get("title") or "",
        category=clip.get("category", "other"),
    )
    return rec


@app.get("/api/music/search")
def search_music(
    q: str = "",
    category: str = "all",
    vocal: str = "all",
    lang: str = "",
    limit: int = 25,
):
    from .music_providers import manager, CATEGORY_LABELS
    vocal_type = vocal if vocal in ("instrumental", "vocal") else None
    tracks = manager.search_all(
        query=q,
        category=category,
        vocal_type=vocal_type,
        language=lang,
        commercial_only=True,
        limit=min(50, max(5, limit)),
    )
    return {
        "tracks": tracks,
        "providers": manager.get_provider_status(),
        "categories": CATEGORY_LABELS,
    }


@app.get("/api/music/stream")
def stream_music_preview(id: str):
    from .music_providers import manager
    file_path = manager.resolve_track_file(id)
    if not file_path or not file_path.is_file():
        raise HTTPException(404, "Audio track not found")
    media_type = "audio/mpeg" if file_path.suffix.lower() == ".mp3" else "audio/wav"
    return FileResponse(file_path, media_type=media_type)


@app.post("/api/music/upload")
async def upload_user_music(file: UploadFile = File(...)):
    from .music_providers import USER_IMPORTS_DIR, manager
    if not file.filename:
        raise HTTPException(400, "No filename provided")
    ext = Path(file.filename).suffix.lower()
    if ext not in (".mp3", ".wav", ".m4a", ".aac"):
        raise HTTPException(400, "Supported formats: .mp3, .wav, .m4a, .aac")
    USER_IMPORTS_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^\w\-.]", "_", file.filename)
    target = USER_IMPORTS_DIR / safe_name
    with open(target, "wb") as f:
        shutil.copyfileobj(file.file, f)
    track_info = manager.providers["user_import"].get_track(f"user_import:{safe_name}")
    return {"ok": True, "track": track_info}


@app.get("/api/bgm/tracks")
def get_bgm_tracks():
    from . import bgm
    return {
        "tracks": bgm.list_tracks(),
        "categories": bgm.CATEGORY_LABELS,
        "ducking_profiles": bgm.DUCKING_PROFILES,
    }


@app.post("/api/jobs/{jid}/clips/{cid}/bgm")
def update_clip_bgm(jid: str, cid: str, body: dict = Body(...)):
    job = _job_or_404(jid)
    clip = next((c for c in job["clips"] if c["id"] == cid), None)
    if not clip:
        raise HTTPException(404, "No such clip")
    if job["status"] in ("queued", "running") or clip.get("status") in ("queued", "rendering"):
        raise HTTPException(409, "This clip is still being made. Try again when it has finished.")

    from . import bgm
    track_id = str(body.get("track", "none"))
    raw_vol = body.get("volume", 18)
    try:
        vol_f = float(raw_vol)
        vol = (vol_f / 100.0) if vol_f > 1.0 else vol_f
    except (ValueError, TypeError):
        vol = 0.18
    vol = max(0.02, min(0.60, vol))
    ducking = bool(body.get("ducking", True))
    ducking_profile = str(body.get("ducking_profile", "medium"))
    spectral_carve = bool(body.get("spectral_carve", True))
    fade_in = body.get("fade_in")
    fade_out = body.get("fade_out")
    fade_in_val = float(fade_in) if fade_in is not None else None
    fade_out_val = float(fade_out) if fade_out is not None else None
    start_offset = float(body.get("start_offset", 0.0))

    clip_dir = Path(job["dir"]) / "clips"
    clip_file = clip_dir / clip["file"]
    if not clip_file.is_file():
        raise HTTPException(404, "Clip file not found on disk")

    bgm_path = bgm.resolve_track(track_id, clip)
    tmp_out = clip_dir / f"{clip['id']}.bgm_tmp.mp4"
    try:
        ok = bgm.mix_clip_bgm(
            clip_file,
            bgm_path,
            tmp_out,
            volume=vol,
            ducking=ducking,
            ducking_profile=ducking_profile,
            spectral_carve=spectral_carve,
            fade_in=fade_in_val,
            fade_out=fade_out_val,
            start_offset=start_offset,
        )
        if ok and tmp_out.is_file():
            shutil.move(str(tmp_out), str(clip_file))
            from . import copilot
            new_s = copilot.extract_clip_state(clip)
            new_s["bgm_track"] = track_id
            new_s["bgm_vol"] = int(round(vol * 100))
            new_s["bgm_ducking"] = ducking
            new_s["bgm_profile"] = ducking_profile
            new_s["bgm_spectral_carve"] = spectral_carve
            new_s["bgm_offset"] = start_offset
            if fade_in_val is not None:
                new_s["fade_in"] = fade_in_val
            if fade_out_val is not None:
                new_s["fade_out"] = fade_out_val
            copilot.push_history(clip, new_s, f"Manual update: {track_id} ({int(round(vol * 100))}%)")
            clip["version"] = int(clip.get("version", 1)) + 1
            jobs.save(job)
            return {
                "ok": True,
                "clip": clip,
                "version": clip["version"],
                "can_undo": copilot.can_undo(clip),
                "can_redo": copilot.can_redo(clip),
            }
        else:
            raise HTTPException(500, "Failed to update background music")
    finally:
        if tmp_out.is_file():
            tmp_out.unlink(missing_ok=True)


@app.post("/api/jobs/{jid}/clips/{cid}/copilot")
def copilot_edit_clip(jid: str, cid: str, body: dict = Body(...)):
    job = _job_or_404(jid)
    clip = next((c for c in job["clips"] if c["id"] == cid), None)
    if not clip:
        raise HTTPException(404, "No such clip")
    if job["status"] in ("queued", "running") or clip.get("status") in ("queued", "rendering"):
        raise HTTPException(409, "This clip is still being made. Try again when it has finished.")

    from . import copilot
    prompt = str(body.get("prompt", "")).strip()
    if not prompt:
        raise HTTPException(400, "Instruction prompt is required")
    current_time = float(body.get("current_time", 0.0))

    res = copilot.execute_copilot_command(job, clip, prompt, current_time)
    jobs.save(job)
    return res


@app.post("/api/jobs/{jid}/clips/{cid}/undo")
def undo_clip_edit(jid: str, cid: str):
    job = _job_or_404(jid)
    clip = next((c for c in job["clips"] if c["id"] == cid), None)
    if not clip:
        raise HTTPException(404, "No such clip")

    from . import copilot
    clip_dir = Path(job.get("dir", "")) / "clips"
    clip_file = clip_dir / clip.get("file", f"{clip['id']}.mp4")

    success, desc = copilot.undo_history(clip)
    if not success:
        return {
            "ok": False,
            "description": desc,
            "clip": clip,
            "can_undo": False,
            "can_redo": copilot.can_redo(clip),
        }

    if clip_file.is_file():
        copilot._remux_clip_to_state(clip_file, clip)
        clip["version"] = int(clip.get("version", 1)) + 1
    jobs.save(job)
    return {
        "ok": True,
        "description": desc,
        "clip": clip,
        "can_undo": copilot.can_undo(clip),
        "can_redo": copilot.can_redo(clip),
    }


@app.post("/api/jobs/{jid}/clips/{cid}/redo")
def redo_clip_edit(jid: str, cid: str):
    job = _job_or_404(jid)
    clip = next((c for c in job["clips"] if c["id"] == cid), None)
    if not clip:
        raise HTTPException(404, "No such clip")

    from . import copilot
    clip_dir = Path(job.get("dir", "")) / "clips"
    clip_file = clip_dir / clip.get("file", f"{clip['id']}.mp4")

    success, desc = copilot.redo_history(clip)
    if not success:
        return {
            "ok": False,
            "description": desc,
            "clip": clip,
            "can_undo": copilot.can_undo(clip),
            "can_redo": False,
        }

    if clip_file.is_file():
        copilot._remux_clip_to_state(clip_file, clip)
        clip["version"] = int(clip.get("version", 1)) + 1
    jobs.save(job)
    return {
        "ok": True,
        "description": desc,
        "clip": clip,
        "can_undo": copilot.can_undo(clip),
        "can_redo": copilot.can_redo(clip),
    }


@app.get("/api/sfx/{name}")
def get_sound_effect(name: str):
    clean_name = re.sub(r"[^a-zA-Z0-9_\-]", "", name)
    sfx_file = config.ROOT / "data" / "sfx" / f"{clean_name}.wav"
    if not sfx_file.is_file():
        raise HTTPException(404, f"Sound effect '{clean_name}' not found")
    return FileResponse(str(sfx_file), media_type="audio/wav")



@app.delete("/api/jobs/{jid}")
def delete_job(jid: str):
    job = _job_or_404(jid)
    # 1. Stop if live stream
    if jid in live.SESSIONS:
        try:
            live.SESSIONS[jid].stop("Deleted by user")
        except Exception:
            pass
    # 2. Stop if running/queued video
    jobs.cancel_job(jid, "Deleted by user")
    # 3. Permanently wipe all files and data
    jobs.delete(jid)
    return {"ok": True}


@app.post("/api/jobs/{jid}/stop")
@app.post("/api/jobs/{jid}/cancel")
def stop_single_job(jid: str):
    job = _job_or_404(jid)
    if jid in live.SESSIONS:
        try:
            live.SESSIONS[jid].stop("Stopped by you")
            return {"ok": True, "status": "stopped"}
        except Exception as e:
            raise HTTPException(400, str(e))
    stopped = jobs.cancel_job(jid, "Stopped by you")
    return {"ok": stopped, "status": "cancelled"}

@app.post("/api/jobs/{jid}/clear-data")
def clear_job_data(jid: str):
    return delete_job(jid)


# ============================================================ Downloader API
from . import downloader

@app.post("/api/downloader/inspect")
def downloader_inspect(body: dict = Body(...)):
    url = str(body.get("url") or "").strip()
    if not url:
        raise HTTPException(400, "Please paste a video link.")
    try:
        return downloader.inspect_video(url)
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/api/downloader/download")
def downloader_start(body: dict = Body(...)):
    url = str(body.get("url") or "").strip()
    format_id = str(body.get("format_id") or "best").strip()
    title = str(body.get("title") or "").strip()
    quality_label = str(body.get("quality_label") or "").strip()
    if not url:
        raise HTTPException(400, "Please paste a video link.")
    try:
        return downloader.start_download(url, format_id, title=title, quality_label=quality_label)
    except Exception as e:
        raise HTTPException(400, str(e))


@app.get("/api/downloader/status/{did}")
def downloader_status(did: str):
    t = downloader.get_download(did)
    if not t:
        raise HTTPException(404, "Download task not found.")
    return t


@app.get("/api/downloader/history")
def downloader_history():
    return {"downloads": downloader.list_downloads()}


@app.delete("/api/downloader/{did}")
def downloader_remove(did: str):
    ok = downloader.delete_download(did)
    return {"ok": ok}


@app.get("/api/downloader/file/{did}")
def downloader_file(did: str):
    f = downloader.get_download_file(did)
    if not f or not f.is_file():
        raise HTTPException(404, "Download file not ready or not found.")
    from urllib.parse import quote
    task = downloader.get_download(did) or {}
    safe_title = (task.get("title") or "download").replace('"', "").strip()
    ext = f.suffix.lstrip(".") or "mp4"
    filename = f"{safe_title}.{ext}" if not safe_title.endswith(f".{ext}") else safe_title
    encoded_filename = quote(filename)
    return FileResponse(
        str(f),
        media_type="application/octet-stream",
        filename=filename,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}"}
    )



def _pairs(v, limit=300) -> list:
    """[[video id, clip id], ...] from the page, checked."""
    out = []
    for x in (v if isinstance(v, list) else [])[:limit]:
        if isinstance(x, (list, tuple)) and len(x) == 2 and all(isinstance(y, str) and re.fullmatch(r"[\w\-]{1,60}", y) for y in x):
            out.append((x[0], x[1]))
    return out


@app.delete("/api/jobs/{jid}/clips/{cid}")
def delete_clip(jid: str, cid: str):
    _job_or_404(jid)
    try:
        if not account.delete_clip(jid, cid):
            raise HTTPException(404, "No such clip")
    except account.Busy as e:
        raise HTTPException(409, str(e))
    return {"ok": True}


@app.post("/api/bulk/delete")
def bulk_delete(body: dict = Body(...)):
    _throttle("bulkdel:" + ctx.uid(), 30, 600)
    vids = [x for x in (body.get("videos") if isinstance(body.get("videos"), list) else [])[:300]
            if isinstance(x, str) and re.fullmatch(r"[\w\-]{8,60}", x)]
    return account.delete_many(vids, _pairs(body.get("clips")))


@app.get("/api/clips.zip")
def clips_zip(ids: str = ""):
    """Many clips as one download. `ids` is video.clip pairs separated by commas."""
    _throttle("zip:" + ctx.uid(), 12, 600, "Give it a moment: you just downloaded several groups of clips.")
    pairs = _pairs([p.split(".", 1) for p in ids.split(",") if "." in p][:300])
    try:
        f = account.zip_clips(pairs)
    except ValueError as e:
        raise HTTPException(400, str(e))
    from starlette.background import BackgroundTask
    return FileResponse(f, filename=f"clipflow-clips-{len(pairs)}.zip", media_type="application/zip",
                        headers={"Cache-Control": "private, no-store"}, background=BackgroundTask(lambda: f.unlink(missing_ok=True)))


@app.delete("/api/creators/{cid}")
def delete_creator(cid: str):
    _throttle("cdel:" + ctx.uid(), 30, 600)
    try:
        r = account.delete_creator(cid)
    except account.Busy as e:
        raise HTTPException(409, str(e))
    if not r.get("ok"):
        raise HTTPException(404, "No such creator")
    return r


@app.post("/api/account/delete")
def delete_my_account(request: Request, body: dict = Body(...)):
    """Deletes the signed-in account and everything in it. The page asks for the email to be typed, so it cannot
    happen by a stray click or a request the person did not mean to make."""
    me_ = _me(request)
    if str(body.get("confirm") or "").strip().lower() != me_.email.lower():
        raise HTTPException(400, "Type your email address exactly to confirm.")
    try:
        account.delete_account(me_.id)
    except account.Busy as e:
        raise HTTPException(409, str(e))
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(auth.cookie_args("x")["key"], path="/")
    return resp


@app.get("/media/{jid}/{name}")
def media_file(jid: str, name: str, download: int = 0):
    if not re.fullmatch(r"[\w\-]+\.(mp4|jpg)", name):
        raise HTTPException(404)
    job = _job_or_404(jid)
    jdir = Path(job["dir"])
    f = jdir / "clips" / name
    if not f.is_file():
        f = jdir / name

    # If it's a thumbnail or cover that doesn't exist on disk, attempt instant frame extraction
    if not f.is_file() and name.endswith(".jpg"):
        try:
            (jdir / "clips").mkdir(parents=True, exist_ok=True)
            # Case A: Clip cover (e.g. clip01.jpg -> clip01.mp4)
            mp4_clip = jdir / "clips" / name.replace(".jpg", ".mp4")
            if mp4_clip.is_file():
                media.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "00:00:01", "-i", str(mp4_clip),
                           "-frames:v", "1", "-vf", "scale=720:-2", "-q:v", "3", str(jdir / "clips" / name)])
                f = jdir / "clips" / name
            # Case B: Video job thumb.jpg (from source_path or video.mp4 or any available clip)
            elif name == "thumb.jpg":
                src_video = None
                if job.get("source_path") and Path(job["source_path"]).is_file():
                    src_video = Path(job["source_path"])
                elif (jdir / "video.mp4").is_file():
                    src_video = jdir / "video.mp4"
                else:
                    mp4s = list((jdir / "clips").glob("*.mp4"))
                    if mp4s:
                        src_video = mp4s[0]
                if src_video and src_video.is_file():
                    media.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "00:00:02", "-i", str(src_video),
                               "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "3", str(jdir / "clips" / "thumb.jpg")])
                    f = jdir / "clips" / "thumb.jpg"
        except Exception:
            pass

    if not f.is_file():
        raise HTTPException(404)
    return FileResponse(f, filename=name if download else None, headers={"Cache-Control": "private, max-age=300"})


# ================================================================ creators and live recording
def _channel_ok(body: dict):
    links = [str(body.get("channel") or "").strip()]
    chs = body.get("channels")
    if chs is not None and not isinstance(chs, dict):
        raise HTTPException(400, "Bad channel list.")
    for plat, url in (chs or {}).items():
        url = str(url or "").strip()
        if url and creators.platform_key(url) != plat:
            raise HTTPException(400, f"That link isn't a {plat.title()} channel.")
        links.append(url)
    for ch in links:
        if ch and not media.site_allowed(live.normalize(ch)):
            raise HTTPException(400, "Channel links must be from YouTube, Twitch or Kick.")


@app.get("/api/admin/email-preview")
def email_preview(request: Request, kind: str = "verify"):
    """What account emails look like, for admins."""
    from . import mailer
    _admin(request)
    if kind == "reset":
        page = mailer.preview("Reset your password", "Someone asked to reset the password for this ClipFlow account. If that was you, choose a new one below.",
                              "Choose a new password", config.PUBLIC_URL + "/reset?t=example",
                              "The link works for one hour. If you didn't ask for this, ignore this email and your password stays the same.")
    else:
        page = mailer.preview()
    return HTMLResponse(page, headers={"Cache-Control": "no-store"})


@app.post("/api/admin/test-email")
def test_email(request: Request):
    """Send the confirm-email template to the admin, to check the email service works."""
    from . import mailer
    me_ = _admin(request)
    if not mailer.ready():
        raise HTTPException(400, "No email service is set up yet. Add the CLIPFLOW_SMTP settings to .env first.")
    mailer.send(me_.email, "ClipFlow test email", "Your emails are working",
                "This is a test from your ClipFlow server. Account emails like this one will now reach people.",
                "Open ClipFlow", config.PUBLIC_URL + "/app", "You can ignore this message.")
    return {"sent_to": me_.email}


@app.post("/api/feedback")
def send_feedback(request: Request, body: dict = Body(...)):
    from . import feedback
    u = _me(request)
    try:
        auth.throttle("feedback:" + u.id, 10, 3600)
        return feedback.submit(u.id, str(body.get("kind", "")), str(body.get("message", "")),
                               str(body.get("page", "")), str(body.get("context", "")))
    except auth.AuthError:
        raise HTTPException(429, "You've sent a lot of messages in the last hour. Try again a bit later.")
    except feedback.Refused as e:
        raise HTTPException(400, str(e))


@app.get("/api/admin/feedback")
def admin_feedback(request: Request, status: str = ""):
    from . import feedback
    _admin(request)
    return feedback.listing(status)


@app.post("/api/admin/feedback/{fid}")
def admin_feedback_status(request: Request, fid: int, body: dict = Body(...)):
    from . import feedback
    _admin(request)
    try:
        feedback.set_status(fid, str(body.get("status", "")))
    except feedback.Refused as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.get("/api/notifications")
def notifications_list():
    from . import notices
    return notices.mine()


@app.post("/api/notifications/read")
def notifications_read():
    from . import notices
    notices.read_all()
    return {"ok": True}


@app.get("/api/me/photo")
def my_photo(request: Request):
    u = _me(request)
    got = auth.photo(u.id) if u else None
    if not got:
        raise HTTPException(404)
    return FileResponse(got[0], media_type=got[1], headers={"Cache-Control": "private, max-age=86400"})


@app.get("/api/channel-preview")
def channel_preview(request: Request, url: str = ""):
    url = url.strip()[:300]
    if not url or not media.site_allowed(live.normalize(url)):
        raise HTTPException(400, "Paste a YouTube, Twitch or Kick channel link.")
    try:
        auth.throttle(f"chanprev:{_me(request).id}", 12, 60)
    except auth.AuthError:
        raise HTTPException(429, "Too many lookups at once. Wait a moment.")
    try:
        return _lookup(profiles.preview, url)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "Couldn't open that channel. Check the link.")


@app.get("/api/creators/{cid}/avatar")
def creator_avatar(cid: str, p: str = ""):
    c = creators.get(cid)
    if not c:
        raise HTTPException(404)
    key = p if p in creators.PLATFORMS else creators.platform_key(c["channel"])
    prof = (c.get("profiles") or {}).get(key) or {}
    f = creators.root(cid) / f"avatar-{key}.img"
    if not f.is_file() or prof.get("pic") not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(404)
    return FileResponse(f, media_type=prof["pic"], headers={"Cache-Control": "private, max-age=86400"})


@app.get("/api/creators")
def list_creators():
    return _creator_rows()


@app.post("/api/creators")
def new_creator(body: dict = Body(...)):
    _channel_ok(body)
    if len(creators.all_creators()) >= config.MAX_CREATORS:
        raise HTTPException(400, f"This server allows {config.MAX_CREATORS} creators per account.")
    try:
        c = creators.create(body)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if c.get("channels"):
        profiles.refresh(c["id"], force=True)
    return c


@app.put("/api/creators/{cid}")
def edit_creator(cid: str, body: dict = Body(...)):
    _throttle("cedit:" + ctx.uid(), 60, 600)
    _channel_ok(body)
    try:
        c = creators.update(cid, body)
    except KeyError:
        raise HTTPException(404, "No such creator")
    except ValueError as e:
        raise HTTPException(400, str(e))
    s = live.active_for(cid)
    if s:
        s.settings = c  # new settings apply to the running recording straight away
    if "channels" in body or "channel" in body:
        profiles.refresh(cid, force=True)
    if body.get("auto_watch") and c.get("auto_watch") and not s:
        live.check_now(cid)    # if they are live right now, recording starts within seconds
    return c


@app.post("/api/creators/{cid}/live")
def go_live(cid: str, body: dict = Body(default={})):
    _need_verified()
    try:
        c = creators.get(cid)
    except ValueError:
        c = None
    if not c:
        raise HTTPException(404, "No such creator")
    # the stream the user is watching, else where they are live right now, else the channel chosen in Setup
    on_air = [p["channel"] for k, p in (c.get("profiles") or {}).items() if p.get("live") and c["channels"].get(k) == p.get("channel")]
    asked = str((body or {}).get("channel") or "")
    url = asked if asked in c["channels"].values() else c["channel"] if c["channel"] in on_air or not on_air else on_air[0]
    try:
        return jobs.public(live.start_session(c, url))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/live/{jid}/stop")
def stop_live(jid: str):
    s = live.mine(jid)
    if not s:
        raise HTTPException(404, "This recording has already ended")
    s.stop()
    return {"ok": True}


@app.post("/api/live/{jid}/clip")
def clip_now(jid: str, body: dict = Body(...)):
    s = live.mine(jid)
    _throttle("clipnow:" + ctx.uid(), 10, 60, "Give it a moment: your last clips are still being made.")
    
    # 1. Active live session
    if s and not s.ended:
        if len(s.manual) >= 5:
            raise HTTPException(429, "Give it a moment: several clips are currently being prepared.")
        try:
            if "start" in body and body["start"] is not None and "end" in body and body["end"] is not None:
                s.clip_range(float(body["start"]), float(body["end"]), body.get("title"))
            else:
                sec = float(body.get("seconds", 30))
                s.clip_last(sec, body.get("title"))
            return {"ok": True, "active": True}
        except (ValueError, TypeError) as e:
            raise HTTPException(400, str(e))
            
    # 2. Stopped live recording with buffer still on disk
    job = jobs.get(jid)
    if not job:
        raise HTTPException(404, "Recording not found.")
    try:
        clip_res = live.clip_stopped_job(
            job,
            start=body.get("start"),
            end=body.get("end"),
            seconds=body.get("seconds"),
            title=body.get("title")
        )
        return {"ok": True, "active": False, "clip": clip_res}
    except ValueError as e:
        raise HTTPException(400, str(e))



@app.post("/api/live/{jid}/auto-clips")
def auto_clips_endpoint(jid: str, body: dict = Body(...)):
    _throttle("autoclips:" + ctx.uid(), 5, 60, "Give it a moment: clip generation is currently running.")
    job = jobs.get(jid)
    if not job:
        raise HTTPException(404, "Recording not found.")
    try:
        count = int(body.get("count", 5))
        min_len = int(body.get("min_len", 15))
        max_len = int(body.get("max_len", 60))
        style = body.get("style")
        layout = body.get("layout")
        clips = live.auto_clip_recording(job, count=count, min_len=min_len, max_len=max_len, style=style, layout=layout)
        return {"ok": True, "count": len(clips), "clips": clips}
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Failed to generate clips: {e}")


@app.post("/api/live/{jid}/purge-buffer")
def purge_single_live_buffer(jid: str):
    try:
        res = jobs.purge_live_buffer(jid)
        return res
    except ValueError as e:
        raise HTTPException(404, str(e))


@app.post("/api/live/purge-all")
def purge_all_buffers_endpoint():
    res = jobs.purge_all_live_buffers()
    return res


@app.get("/api/live/{jid}/stream-info")
def get_stream_info(jid: str):
    s = live.mine(jid)
    if s and not s.ended:
        elapsed = s.samples / live.SR
        return {"active": True, "elapsed": round(elapsed, 1), "buffer_mb": jobs.buffer_size_mb(s.job)}
    job = jobs.get(jid)
    if not job:
        raise HTTPException(404, "Recording not found.")
    return {
        "active": False,
        "duration": job.get("duration", 0),
        "buffer_mb": jobs.buffer_size_mb(job),
        "buffer_purged": bool(job.get("buffer_purged", False)),
        "clips_count": len(job.get("clips") or [])
    }


# ================================================================ cloud-side live recording
@app.post("/api/live/{jid}/cloud-record")
def cloud_record_start(jid: str, body: dict = Body(default={})):
    _need_verified()
    from . import creators
    c = creators.get(jid)
    if not c:
        raise HTTPException(404, "No such creator")
    stream_url = str(body.get("stream_url") or c.get("channel", ""))
    if not stream_url:
        raise HTTPException(400, "No stream URL configured for this creator")
    try:
        meta = live.start_cloud_recording(jid, stream_url, ctx.uid())
        return {"ok": True, "recording": meta}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/live/cloud-recordings/{rec_id}/stop")
def cloud_record_stop(rec_id: str):
    _need_verified()
    meta = live.stop_cloud_recording(rec_id)
    if not meta:
        raise HTTPException(404, "Cloud recording not found")
    if meta.get("user") != ctx.uid():
        raise HTTPException(403, "Not your recording")
    return {"ok": True, "recording": meta}


@app.get("/api/live/cloud-recordings")
def cloud_record_list():
    _need_verified()
    recordings = live.list_cloud_recordings(ctx.uid())
    return {"ok": True, "recordings": recordings}


@app.get("/api/live/cloud-recordings/{rec_id}")
def cloud_record_get(rec_id: str):
    _need_verified()
    meta = live.get_cloud_recording(rec_id)
    if not meta:
        raise HTTPException(404, "Cloud recording not found")
    if meta.get("user") != ctx.uid():
        raise HTTPException(403, "Not your recording")
    return {"ok": True, "recording": meta}


@app.get("/api/live/cloud-recordings/{rec_id}/file/{filename}")
def cloud_record_file(rec_id: str, filename: str):
    _need_verified()
    from fastapi.responses import FileResponse
    import re as _re
    if not _re.fullmatch(r"[\w\-\.]+\.(mp4|ts|mkv|webm)", filename):
        raise HTTPException(404, "Invalid file name")
    d = live._cloud_rec_path(rec_id)
    f = d / filename
    if not f.is_file():
        raise HTTPException(404, "File not found")
    meta = live.get_cloud_recording(rec_id)
    if meta and meta.get("user") != ctx.uid():
        raise HTTPException(403, "Not your recording")
    return FileResponse(f, media_type="video/mp4")


# ================================================================ studio enhancement: game events & layouts
@app.post("/api/live/{jid}/game-event")
def live_game_event(jid: str, body: dict = Body(...)):
    """Record a game event on a live session for Four-Signal Peak Detection."""
    from . import live as live_mod
    _need_verified()
    s = live_mod.mine(jid)
    if not s:
        raise HTTPException(404, "Live session not found")
    try:
        s.record_game_event(
            float(body.get("start_sec", 0)),
            float(body.get("end_sec", 0)),
            str(body.get("event_type", "event")),
        )
        return {"ok": True}
    except (ValueError, TypeError) as e:
        raise HTTPException(400, str(e))


@app.get("/api/layouts")
def layout_list():
    """List available video layouts and their descriptions."""
    from . import render as render_mod
    return {"ok": True, "layouts": render_mod.LAYOUTS}


# ================================================================ campaigns
@app.get("/api/campaigns")
def campaigns_list():
    _need_verified()
    from . import campaigns as camp_mod
    return {"ok": True, "campaigns": camp_mod.list_campaigns()}


@app.post("/api/campaigns")
def campaigns_create(body: dict = Body(...)):
    _need_verified()
    from . import campaigns as camp_mod
    try:
        c = camp_mod.create_campaign(body)
        return {"ok": True, "campaign": c}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/campaigns/{cid}")
def campaigns_get(cid: str):
    _need_verified()
    from . import campaigns as camp_mod
    c = camp_mod.get_campaign(cid)
    if not c:
        raise HTTPException(404, "Campaign not found")
    return {"ok": True, "campaign": c}


@app.put("/api/campaigns/{cid}")
def campaigns_update(cid: str, body: dict = Body(...)):
    _need_verified()
    from . import campaigns as camp_mod
    c = camp_mod.update_campaign(cid, body)
    if not c:
        raise HTTPException(404, "Campaign not found")
    return {"ok": True, "campaign": c}


@app.delete("/api/campaigns/{cid}")
def campaigns_delete(cid: str):
    _need_verified()
    from . import campaigns as camp_mod
    if not camp_mod.delete_campaign(cid):
        raise HTTPException(404, "Campaign not found")
    return {"ok": True}


@app.post("/api/campaigns/{cid}/autopost")
def campaigns_autopost(cid: str, body: dict = Body(default={})):
    _need_verified()
    from . import campaigns as camp_mod
    enabled = bool(body.get("enabled", True))
    c = camp_mod.set_autopost(cid, enabled)
    if not c:
        raise HTTPException(404, "Campaign not found")
    return {"ok": True, "campaign": c}


# ================================================================ faceless stories
@app.get("/api/faceless")
def faceless_list():
    _need_verified()
    from . import faceless
    return {"ok": True, "stories": faceless.list_stories()}


@app.post("/api/faceless")
def faceless_create(body: dict = Body(...)):
    _need_verified()
    from . import faceless
    try:
        s = faceless.create_story(body)
        return {"ok": True, "story": s}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/faceless/{sid}")
def faceless_get(sid: str):
    _need_verified()
    from . import faceless
    s = faceless.get_story(sid)
    if not s:
        raise HTTPException(404, "Story not found")
    return {"ok": True, "story": s}


@app.put("/api/faceless/{sid}")
def faceless_update(sid: str, body: dict = Body(...)):
    _need_verified()
    from . import faceless
    s = faceless.update_story(sid, body)
    if not s:
        raise HTTPException(404, "Story not found")
    return {"ok": True, "story": s}


@app.delete("/api/faceless/{sid}")
def faceless_delete(sid: str):
    _need_verified()
    from . import faceless
    if not faceless.delete_story(sid):
        raise HTTPException(404, "Story not found")
    return {"ok": True}


@app.post("/api/faceless/{sid}/generate-script")
def faceless_generate_script(sid: str):
    _need_verified()
    from . import faceless
    try:
        s = faceless.generate_script(sid)
        if not s:
            raise HTTPException(404, "Story not found")
        return {"ok": True, "story": s}
    except RuntimeError as e:
        raise HTTPException(400, str(e))


@app.post("/api/faceless/{sid}/match-b-roll")
def faceless_match_b_roll(sid: str):
    _need_verified()
    from . import faceless
    try:
        s = faceless.match_b_roll(sid)
        if not s:
            raise HTTPException(404, "Story not found")
        return {"ok": True, "story": s}
    except ValueError as e:
        raise HTTPException(400, str(e))


# ================================================================ trend autopilot
@app.get("/api/trend-autopilot")
def trend_list():
    _need_verified()
    from . import trend_autopilot
    return {"ok": True, "trends": trend_autopilot.list_trends()}


@app.post("/api/trend-autopilot")
def trend_create(body: dict = Body(...)):
    _need_verified()
    from . import trend_autopilot
    try:
        t = trend_autopilot.create_trend(body)
        return {"ok": True, "trend": t}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/trend-autopilot/{tid}")
def trend_get(tid: str):
    _need_verified()
    from . import trend_autopilot
    t = trend_autopilot.get_trend(tid)
    if not t:
        raise HTTPException(404, "Trend not found")
    return {"ok": True, "trend": t}


@app.put("/api/trend-autopilot/{tid}")
def trend_update(tid: str, body: dict = Body(...)):
    _need_verified()
    from . import trend_autopilot
    t = trend_autopilot.update_trend(tid, body)
    if not t:
        raise HTTPException(404, "Trend not found")
    return {"ok": True, "trend": t}


@app.delete("/api/trend-autopilot/{tid}")
def trend_delete(tid: str):
    _need_verified()
    from . import trend_autopilot
    if not trend_autopilot.delete_trend(tid):
        raise HTTPException(404, "Trend not found")
    return {"ok": True}


@app.post("/api/trend-autopilot/{tid}/scan")
def trend_scan(tid: str):
    _need_verified()
    from . import trend_autopilot
    try:
        t = trend_autopilot.scan_trends(tid)
        if not t:
            raise HTTPException(404, "Trend not found")
        return {"ok": True, "trend": t}
    except RuntimeError as e:
        raise HTTPException(400, str(e))


@app.post("/api/trend-autopilot/{tid}/draft")
def trend_draft(tid: str):
    _need_verified()
    from . import trend_autopilot
    try:
        t = trend_autopilot.draft_storyline(tid)
        if not t:
            raise HTTPException(404, "Trend not found")
        return {"ok": True, "trend": t}
    except (RuntimeError, ValueError) as e:
        raise HTTPException(400, str(e))


@app.post("/api/trend-autopilot/{tid}/run")
def trend_run(tid: str):
    _need_verified()
    from . import trend_autopilot
    try:
        t = trend_autopilot.autopilot_run(tid)
        if not t:
            raise HTTPException(404, "Trend not found")
        return {"ok": True, "trend": t}
    except (RuntimeError, ValueError) as e:
        raise HTTPException(400, str(e))


# ================================================================ brand kits
@app.get("/api/brand-kits")
def brand_kits_list():
    from . import brand_kit as bk
    _need_verified()
    return {"ok": True, "kits": bk.list_brand_kits()}


@app.post("/api/brand-kits")
def brand_kits_create(body: dict = Body(...)):
    from . import brand_kit as bk
    _need_verified()
    try:
        kit = bk.create_brand_kit(body)
        return {"ok": True, "kit": kit}
    except (RuntimeError, ValueError) as e:
        raise HTTPException(400, str(e))


@app.get("/api/brand-kits/{kid}")
def brand_kits_get(kid: str):
    from . import brand_kit as bk
    _need_verified()
    kit = bk.get_brand_kid(kid)
    if not kit:
        raise HTTPException(404, "Brand kit not found")
    return {"ok": True, "kit": kit}


@app.put("/api/brand-kits/{kid}")
def brand_kits_update(kid: str, body: dict = Body(...)):
    from . import brand_kit as bk
    _need_verified()
    kit = bk.update_brand_kit(kid, body)
    if not kit:
        raise HTTPException(404, "Brand kit not found")
    return {"ok": True, "kit": kit}


@app.delete("/api/brand-kits/{kid}")
def brand_kits_delete(kid: str):
    from . import brand_kit as bk
    _need_verified()
    if not bk.delete_brand_kit(kid):
        raise HTTPException(404, "Brand kit not found")
    return {"ok": True}


@app.post("/api/brand-kits/{kid}/default")
def brand_kits_default(kid: str):
    from . import brand_kit as bk
    _need_verified()
    kit = bk.set_default_brand_kit(kid)
    if not kit:
        raise HTTPException(404, "Brand kit not found")
    return {"ok": True, "kit": kit}


@app.get("/api/brand-kits/default")
def brand_kits_default_get():
    from . import brand_kit as bk
    _need_verified()
    kit = bk.get_default_brand_kit()
    return {"ok": True, "kit": kit}


# ================================================================ digital twins
@app.get("/api/digital-twins")
def digital_twins_list():
    from . import digital_twin as dt
    _need_verified()
    return {"ok": True, "twins": dt.list_digital_twins()}


@app.post("/api/digital-twins")
def digital_twins_create(body: dict = Body(...)):
    from . import digital_twin as dt
    _need_verified()
    try:
        twin = dt.create_digital_twin(body)
        return {"ok": True, "twin": twin}
    except (RuntimeError, ValueError) as e:
        raise HTTPException(400, str(e))


@app.get("/api/digital-twins/{tid}")
def digital_twins_get(tid: str):
    from . import digital_twin as dt
    _need_verified()
    twin = dt.get_digital_twin(tid)
    if not twin:
        raise HTTPException(404, "Digital twin not found")
    return {"ok": True, "twin": twin}


@app.put("/api/digital-twins/{tid}")
def digital_twins_update(tid: str, body: dict = Body(...)):
    from . import digital_twin as dt
    _need_verified()
    twin = dt.update_digital_twin(tid, body)
    if not twin:
        raise HTTPException(404, "Digital twin not found")
    return {"ok": True, "twin": twin}


@app.delete("/api/digital-twins/{tid}")
def digital_twins_delete(tid: str):
    from . import digital_twin as dt
    _need_verified()
    if not dt.delete_digital_twin(tid):
        raise HTTPException(404, "Digital twin not found")
    return {"ok": True}


@app.post("/api/digital-twins/{tid}/default")
def digital_twins_default(tid: str):
    from . import digital_twin as dt
    _need_verified()
    twin = dt.set_default_digital_twin(tid)
    if not twin:
        raise HTTPException(404, "Digital twin not found")
    return {"ok": True, "twin": twin}


@app.get("/api/digital-twins/languages")
def digital_twins_languages():
    from . import digital_twin as dt
    _need_verified()
    return {"ok": True, "languages": dt.get_supported_languages()}


# ================================================================ creator pages
@app.get("/api/creator-page")
def creator_page_get():
    from . import creator_page as cp
    _need_verified()
    page = cp.get_my_creator_page()
    return {"ok": True, "page": page}


@app.post("/api/creator-page")
def creator_page_save(body: dict = Body(...)):
    from . import creator_page as cp
    _need_verified()
    try:
        page = cp.create_or_update_creator_page(body)
        return {"ok": True, "page": page}
    except (RuntimeError, ValueError) as e:
        raise HTTPException(400, str(e))


@app.delete("/api/creator-page")
def creator_page_delete():
    from . import creator_page as cp
    _need_verified()
    if not cp.delete_creator_page():
        raise HTTPException(404, "Creator page not found")
    return {"ok": True}


@app.get("/api/creator-page/{user_id}")
def creator_page_public(user_id: str):
    from . import creator_page as cp
    page = cp.get_creator_page_with_brand(user_id)
    if not page:
        raise HTTPException(404, "Creator page not found")
    return {"ok": True, "page": page}


# ================================================================ AI presenters
@app.get("/api/ai-presenters")
def ai_presenters_list():
    from . import ai_presenter as ap
    _need_verified()
    return {"ok": True, "presenters": ap.list_ai_presenters()}


@app.post("/api/ai-presenters")
def ai_presenters_create(body: dict = Body(...)):
    from . import ai_presenter as ap
    _need_verified()
    try:
        presenter = ap.create_ai_presenter(body)
        return {"ok": True, "presenter": presenter}
    except (RuntimeError, ValueError) as e:
        raise HTTPException(400, str(e))


@app.get("/api/ai-presenters/{pid}")
def ai_presenters_get(pid: str):
    from . import ai_presenter as ap
    _need_verified()
    presenter = ap.get_ai_presenter(pid)
    if not presenter:
        raise HTTPException(404, "AI presenter not found")
    return {"ok": True, "presenter": presenter}


@app.put("/api/ai-presenters/{pid}")
def ai_presenters_update(pid: str, body: dict = Body(...)):
    from . import ai_presenter as ap
    _need_verified()
    presenter = ap.update_ai_presenter(pid, body)
    if not presenter:
        raise HTTPException(404, "AI presenter not found")
    return {"ok": True, "presenter": presenter}


@app.delete("/api/ai-presenters/{pid}")
def ai_presenters_delete(pid: str):
    from . import ai_presenter as ap
    _need_verified()
    if not ap.delete_ai_presenter(pid):
        raise HTTPException(404, "AI presenter not found")
    return {"ok": True}


@app.post("/api/ai-presenters/{pid}/default")
def ai_presenters_default(pid: str):
    from . import ai_presenter as ap
    _need_verified()
    presenter = ap.set_default_ai_presenter(pid)
    if not presenter:
        raise HTTPException(404, "AI presenter not found")
    return {"ok": True, "presenter": presenter}


@app.post("/api/ai-presenters/{pid}/teleprompter")
def ai_presenters_teleprompter(pid: str):
    from . import ai_presenter as ap
    _need_verified()
    try:
        result = ap.generate_teleprompter_script(pid)
        if not result:
            raise HTTPException(404, "AI presenter not found")
        return {"ok": True, "presenter": result}
    except (RuntimeError, ValueError) as e:
        raise HTTPException(400, str(e))


# ================================================================ AI usage
@app.get("/api/usage")
def ai_usage():
    return usage.summary({c["id"]: c["name"] for c in creators.all_creators()})


# ---------------------------------------------------------------- the AI key and model, set from the dashboard
# Only the owner (or an admin, when accounts are on) reaches these. The key is never sent back to the page.
def _ai_error(e) -> str:
    return safe.friendly(e, 300).replace(ai.key() or "\0", "<key>")


@app.get("/api/ai")
def ai_get(request: Request):
    _admin(request)
    return ai.public()


@app.put("/api/ai")
def ai_put(request: Request, body: dict = Body(...)):
    _admin(request)
    k = body.get("key")
    try:
        out = ai.save(body.get("provider"), body.get("models"), body.get("base_url") or "",
                      None if k is None or (isinstance(k, str) and not k.strip() and not body.get("remove_key")) else str(k))
    except (ValueError, TypeError) as e:
        raise HTTPException(400, str(e))
    usage.forget_all()
    ctx.bump()
    return out


@app.post("/api/ai/models")
def ai_models(request: Request, body: dict = Body(default={})):
    _admin(request)
    _throttle("aimodels:" + ctx.uid(), 30, 600)
    try:
        return {"models": ai.list_models(body.get("provider"), body.get("base_url"), body.get("key"))}
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, "The service did not give its list of models. Check the key, or type the model yourself. " + _ai_error(e)[:160])


@app.post("/api/ai/test")
def ai_test(request: Request):
    _admin(request)
    _throttle("aitest:" + ctx.uid(), 20, 600)
    try:
        return ai.test()
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, ai.explain(e) or "The AI did not answer: " + _ai_error(e))


# ================================================================ posting, accounts, settings
@app.get("/api/overview")
def overview():
    return posting.overview()


@app.get("/api/settings")
def get_settings():
    return accounts.public_settings()


@app.put("/api/settings")
def put_settings(body: dict = Body(...)):
    try:
        accounts.save_settings(body)
    except (ValueError, TypeError) as e:
        raise HTTPException(400, str(e))
    return accounts.public_settings()


@app.get("/api/accounts")
def list_accounts():
    return accounts.list_accounts()


@app.delete("/api/accounts/{aid}")
def remove_account(aid: str):
    accounts.remove(aid)
    return {"ok": True}


# ---------------------------------------------------------------- connecting YouTube, Instagram and TikTok
# Connect sends the browser to the platform's own sign-in page; the platform sends it back here, and the person lands
# on Settings, Connected apps, with the account added (or a message saying what went wrong).
def _back(**q):
    from urllib.parse import urlencode as _ue
    return RedirectResponse("/app/settings/apps?" + _ue(q), 303)


@app.get("/oauth/{platform}/start")
def connect_start(platform: str):
    if platform not in accounts.PLATFORM_NAMES:
        raise HTTPException(404)
    try:
        return RedirectResponse(accounts.connect_url(platform), 303)
    except ValueError as e:
        return _back(connect_error=str(e))


@app.get("/oauth/{platform}/callback")
def connect_callback(platform: str, code: str = "", state: str = "", error: str = "", error_description: str = "",
                     error_reason: str = ""):
    if platform not in accounts.PLATFORM_NAMES:
        raise HTTPException(404)
    name = accounts.PLATFORM_NAMES[platform]
    if error or not code:
        why = "you cancelled" if error in ("access_denied",) or error_reason == "user_denied" else (error_description or error or "no sign-in code came back")
        return _back(connect_error=f"{name} was not connected: {why[:160]}.")
    try:
        _throttle("connect:" + ctx.uid(), 30, 600)
        acc = accounts.connect_finish(platform, code, state)
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        return _back(connect_error=f"{name} was not connected: {safe.friendly(e, 240)}")
    return _back(connected=platform, name=acc["name"])


@app.get("/pub/{token}.mp4")
def public_clip(token: str):
    """A clip for a platform to fetch while posting it: one clip, one hour, signed (see accounts.clip_link)."""
    got = accounts.read_clip_link(token)
    if not got:
        raise HTTPException(404)
    uid, job_id, name = got
    with ctx.as_user(uid):
        job = jobs.get(job_id) if re.fullmatch(r"[\w\-]{8,60}", job_id) else None
        f = Path(job["dir"]) / "clips" / name if job else None
    if not f or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f, media_type="video/mp4", headers={"Cache-Control": "private, no-store"})


# ---------------------------------------------------------------- where ClipFlow keeps everything (Settings, Storage)
def _on_this_computer(request: Request) -> bool:
    """Is the person sitting at the computer ClipFlow runs on? Only then can a folder window be opened for them."""
    host = request.client.host if request.client else ""
    return host in ("127.0.0.1", "::1", "localhost") and not config.env("CLIPFLOW_TRUST_PROXY")


@app.get("/api/storage")
def storage_get(request: Request):
    from . import storage
    _admin(request)
    return storage.info(_on_this_computer(request))


@app.post("/api/storage/open")
def storage_open(request: Request):
    from . import storage
    _admin(request)
    if not _on_this_computer(request):
        raise HTTPException(400, "The folder can only be opened on the computer ClipFlow runs on.")
    try:
        storage.open_folder()
    except OSError as e:
        raise HTTPException(500, "Couldn't open the folder: " + safe.friendly(e, 200))
    return {"ok": True}


@app.post("/api/storage/pick")
def storage_pick(request: Request):
    from . import storage
    _admin(request)
    if not _on_this_computer(request):
        raise HTTPException(400, "Type the folder's path instead: a folder window can only be shown on the computer ClipFlow runs on.")
    return {"path": storage.pick_folder()}


@app.put("/api/storage")
def storage_put(request: Request, body: dict = Body(...)):
    from . import storage
    _admin(request)
    try:
        if body.get("cancel"):
            storage.cancel_change()
            return storage.info(_on_this_computer(request))
        storage.change(str(body.get("path") or ""), bool(body.get("move", True)))
    except ValueError as e:
        raise HTTPException(400, str(e))
    return storage.info(_on_this_computer(request))


@app.get("/api/apps")
def apps_get(request: Request):
    _admin(request)
    return accounts.apps_public()


@app.put("/api/apps")
def apps_put(request: Request, body: dict = Body(...)):
    _admin(request)
    try:
        return accounts.save_app(str(body.get("platform", "")), body.get("client_id"), body.get("client_secret"))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/posts")
def get_posts_list(
    response: Response,
    status: str | None = None,
    platform: str | None = None,
    search: str | None = None,
    start_time: float | None = None,
    end_time: float | None = None,
    month: int | None = None,
    year: int | None = None,
    limit: int | None = None,
    offset: int = 0,
    envelope: bool = False
):
    all_matching = posting.list_posts(
        status=status, platform=platform, search=search,
        start_time=start_time, end_time=end_time,
        month=month, year=year
    )
    total = len(all_matching)
    response.headers["X-Total-Count"] = str(total)

    if limit is not None:
        off = max(0, int(offset or 0))
        lim = max(1, int(limit))
        items = all_matching[off : off + lim]
    elif offset:
        items = all_matching[int(offset):]
    else:
        items = all_matching

    if envelope:
        return {
            "posts": items,
            "total": total,
            "limit": limit,
            "offset": offset
        }
    return items


@app.get("/api/posts/{pid}")
def get_single_post(pid: str):
    p = posting.get_post(pid)
    if not p:
        raise HTTPException(404, "Post not found")
    return p


@app.post("/api/posts")
def add_posts(body: dict = Body(...)):
    jid = str(body.get("job") or body.get("job_id") or "").strip()
    cid = str(body.get("clip") or body.get("clip_id") or "").strip()
    if not jid:
        raise HTTPException(400, "Missing 'job' parameter.")
    if not cid:
        raise HTTPException(400, "Missing 'clip' parameter.")

    job = jobs.get(jid)
    if not job:
        raise HTTPException(404, f"Job '{jid}' not found.")
    clip = next((c for c in job.get("clips", []) if c.get("id") == cid), None)
    if not clip:
        raise HTTPException(404, f"Clip '{cid}' not found in job.")
    if clip.get("status") != "done":
        raise HTTPException(400, "That clip is not ready (rendering not done).")

    raw_accs = body.get("accounts") or ([body["account"]] if body.get("account") else [])
    if not raw_accs:
        raise HTTPException(400, "Please select at least one account to schedule to.")
    account_ids = [str(a).strip() for a in raw_accs if str(a).strip()][:20]
    if not account_ids:
        raise HTTPException(400, "Please select at least one valid account.")

    target_platform = str(body.get("platform") or "").strip().lower()
    for aid in account_ids:
        acc = accounts.get(aid)
        if not acc:
            raise HTTPException(400, f"Account '{aid}' not found or not connected.")
        if target_platform and acc.get("platform") != target_platform:
            raise HTTPException(400, f"Account '{acc.get('name')}' is on {acc.get('platform')}, not {target_platform}.")

    sched_mode = str(body.get("youtube_schedule_mode") or "clipflow").strip().lower()
    if sched_mode not in ("clipflow", "youtube_native"):
        raise HTTPException(400, f"Invalid youtube_schedule_mode '{sched_mode}': must be 'clipflow' or 'youtube_native'.")
    if sched_mode == "youtube_native":
        for aid in account_ids:
            acc = accounts.get(aid)
            if acc and acc.get("platform") != "youtube":
                raise HTTPException(400, "YouTube native scheduling can only be used with YouTube accounts.")

    privacy = str(body.get("privacy") or "public").strip().lower()
    if privacy not in ("public", "unlisted", "private"):
        raise HTTPException(400, f"Invalid privacy setting '{privacy}': must be 'public', 'unlisted', or 'private'.")

    is_draft = bool(body.get("draft")) or str(body.get("status") or "").strip().lower() == "draft"
    is_now = bool(body.get("now"))
    post_status = "draft" if is_draft else "scheduled"
    raw_due = body.get("due_at") or body.get("schedule_time")
    tz = str(body.get("timezone") or "UTC").strip()

    if post_status == "scheduled" and not is_now:
        if raw_due is None:
            raise HTTPException(400, "Scheduled post requires a future 'due_at' timestamp or date string.")
        try:
            parsed_due = posting.parse_schedule_time(raw_due, tz_name=tz)
        except ValueError as e:
            raise HTTPException(400, f"Invalid date/time format: {e}")
        if parsed_due is None:
            raise HTTPException(400, "Invalid date/time format for 'due_at'.")
        if parsed_due <= time.time():
            raise HTTPException(400, f"Scheduled publication time must be in the future (got {parsed_due:.0f} <= now {time.time():.0f}).")
        if sched_mode == "youtube_native" and parsed_due < time.time() + 60:
            raise HTTPException(400, "YouTube native scheduling requires a publication time at least 1 minute in the future.")
    elif raw_due is not None:
        try:
            parsed_due = posting.parse_schedule_time(raw_due, tz_name=tz)
        except ValueError as e:
            raise HTTPException(400, f"Invalid date/time format: {e}")
    else:
        parsed_due = None

    try:
        made = posting.enqueue(
            job, clip, account_ids,
            now=is_now,
            due_at=parsed_due,
            status=post_status,
            title=body.get("title"),
            description=body.get("description"),
            tags=body.get("tags"),
            hashtags=body.get("hashtags"),
            privacy=privacy,
            youtube_schedule_mode=sched_mode,
            platform_settings=body.get("platform_settings"),
            timezone=tz
        )
    except ValueError as e:
        raise HTTPException(400, str(e))

    if not made:
        raise HTTPException(409, "This clip has already been queued or posted to the selected account(s).")

    return {"queued": len(made), "posts": made}


@app.post("/api/posts/bulk")
def add_bulk_posts(body: dict = Body(...)):
    items = body.get("items") or body.get("clips") or []
    if not items:
        raise HTTPException(400, "No clips provided for bulk scheduling.")
    if not isinstance(items, list):
        raise HTTPException(400, "'items' must be a list of clips to schedule.")

    default_tz = str(body.get("timezone") or "UTC").strip()
    raw_start = body.get("start_due_at") or body.get("start_time")
    try:
        start_due = posting.parse_schedule_time(raw_start, tz_name=default_tz, default_now=True)
    except ValueError as e:
        raise HTTPException(400, f"Invalid start_due_at: {e}")

    try:
        interval_minutes = int(body.get("interval_minutes", 30))
    except (ValueError, TypeError):
        raise HTTPException(400, "interval_minutes must be an integer.")
    if interval_minutes < 0:
        raise HTTPException(400, "interval_minutes cannot be negative.")
    interval_sec = interval_minutes * 60

    bulk_accounts = [str(a).strip() for a in (body.get("accounts") or ([body["account"]] if body.get("account") else [])) if str(a).strip()][:20]
    default_status = "draft" if (body.get("draft") or str(body.get("status") or "").lower() == "draft") else "scheduled"
    default_mode = str(body.get("youtube_schedule_mode") or "clipflow").strip().lower()
    default_privacy = str(body.get("privacy") or "public").strip().lower()

    if default_mode not in ("clipflow", "youtube_native"):
        raise HTTPException(400, f"Invalid youtube_schedule_mode '{default_mode}': must be 'clipflow' or 'youtube_native'.")
    if default_privacy not in ("public", "unlisted", "private"):
        raise HTTPException(400, f"Invalid privacy setting '{default_privacy}': must be 'public', 'unlisted', or 'private'.")

    results = []
    total_made = []
    scheduled_slot_idx = 0

    for idx, it in enumerate(items):
        if not isinstance(it, dict):
            results.append({"index": idx, "ok": False, "status": "failed", "error": "Item must be an object."})
            continue

        jid = str(it.get("job") or it.get("job_id") or "").strip()
        cid = str(it.get("clip") or it.get("clip_id") or "").strip()
        if not jid or not cid:
            results.append({"index": idx, "job": jid, "clip": cid, "ok": False, "status": "failed", "error": "Missing job or clip ID."})
            continue

        job = jobs.get(jid)
        if not job:
            results.append({"index": idx, "job": jid, "clip": cid, "ok": False, "status": "failed", "error": f"Job '{jid}' not found."})
            continue

        clip = next((c for c in job.get("clips", []) if c.get("id") == cid), None)
        if not clip:
            results.append({"index": idx, "job": jid, "clip": cid, "ok": False, "status": "failed", "error": f"Clip '{cid}' not found in job."})
            continue
        if clip.get("status") != "done":
            results.append({"index": idx, "job": jid, "clip": cid, "ok": False, "status": "failed", "error": "Clip is not finished rendering."})
            continue

        item_accs = [str(a).strip() for a in (it.get("accounts") or ([it["account"]] if it.get("account") else [])) if str(a).strip()]
        target_accs = item_accs or bulk_accounts
        if not target_accs:
            results.append({"index": idx, "job": jid, "clip": cid, "ok": False, "status": "failed", "error": "No accounts specified for this clip."})
            continue

        valid_accs = []
        invalid_accs = []
        for aid in target_accs:
            acc = accounts.get(aid)
            if acc:
                valid_accs.append(aid)
            else:
                invalid_accs.append(aid)
        if not valid_accs:
            results.append({"index": idx, "job": jid, "clip": cid, "ok": False, "status": "failed", "error": f"Accounts not found or not connected: {invalid_accs}"})
            continue

        it_mode = str(it.get("youtube_schedule_mode") or default_mode).strip().lower()
        if it_mode == "youtube_native":
            has_non_yt = False
            for aid in valid_accs:
                acc = accounts.get(aid)
                if acc and acc.get("platform") != "youtube":
                    has_non_yt = True
                    break
            if has_non_yt:
                results.append({"index": idx, "job": jid, "clip": cid, "ok": False, "status": "failed", "error": "YouTube native scheduling requires YouTube accounts."})
                continue

        it_tz = str(it.get("timezone") or default_tz).strip()
        it_status = "draft" if (it.get("draft") or str(it.get("status") or "").lower() == "draft") else default_status
        it_privacy = str(it.get("privacy") or default_privacy).strip().lower()

        raw_due = it.get("due_at") or it.get("schedule_time")
        if raw_due is not None:
            try:
                due = posting.parse_schedule_time(raw_due, tz_name=it_tz)
            except ValueError as e:
                results.append({"index": idx, "job": jid, "clip": cid, "ok": False, "status": "failed", "error": f"Invalid due_at: {e}"})
                continue
        elif start_due is not None:
            due = start_due + (scheduled_slot_idx * interval_sec)
        else:
            due = None

        if it_status == "scheduled" and not it.get("now") and due is not None and due <= time.time():
            results.append({"index": idx, "job": jid, "clip": cid, "ok": False, "status": "failed", "error": f"Scheduled publication time must be in the future (got {due:.0f} <= now {time.time():.0f})."})
            continue

        try:
            made = posting.enqueue(
                job, clip, valid_accs,
                now=bool(it.get("now")),
                due_at=due,
                status=it_status,
                title=it.get("title") or body.get("title"),
                description=it.get("description") or body.get("description"),
                tags=it.get("tags") or body.get("tags"),
                hashtags=it.get("hashtags") or body.get("hashtags"),
                privacy=it_privacy,
                youtube_schedule_mode=it_mode,
                timezone=it_tz
            )
        except Exception as e:
            results.append({"index": idx, "job": jid, "clip": cid, "ok": False, "status": "failed", "error": str(e)})
            continue

        if not made:
            results.append({"index": idx, "job": jid, "clip": cid, "ok": False, "status": "failed", "error": "Already queued or duplicate post."})
            continue

        total_made.extend(made)
        scheduled_slot_idx += 1
        results.append({
            "index": idx,
            "job": jid,
            "clip": cid,
            "ok": True,
            "status": "queued",
            "post_ids": [p["id"] for p in made],
            "due_at": due,
            "count": len(made)
        })

    successful_count = sum(1 for r in results if r.get("ok"))
    failed_count = sum(1 for r in results if not r.get("ok"))

    return {
        "total": len(items),
        "queued": len(total_made),
        "successful_clips": successful_count,
        "failed_clips": failed_count,
        "all_successful": failed_count == 0 and successful_count > 0,
        "results": results,
        "posts": total_made
    }


@app.put("/api/posts/{pid}")
def edit_single_post(pid: str, body: dict = Body(...)):
    p = posting.get_post(pid)
    if not p:
        raise HTTPException(404, "Post not found")
    if p.get("status") == "posting":
        raise HTTPException(400, "Cannot edit a post while it is currently uploading.")
    if p.get("status") == "posted":
        raise HTTPException(400, "Cannot edit a post that has already been published.")
    if p.get("native_scheduled") and ("due_at" in body or body.get("status") == "draft"):
        raise HTTPException(400, "Cannot reschedule or un-publish a video already submitted to YouTube's native scheduler.")

    if "due_at" in body and body["due_at"] is not None:
        tz = str(body.get("timezone") or p.get("timezone", "UTC")).strip()
        try:
            new_due = posting.parse_schedule_time(body["due_at"], tz_name=tz)
        except ValueError as e:
            raise HTTPException(400, f"Invalid date/time format: {e}")
        if new_due is None:
            raise HTTPException(400, "Invalid date/time format for 'due_at'.")
        if p.get("status") == "scheduled" and new_due <= time.time():
            raise HTTPException(400, f"Scheduled publication time must be in the future (got {new_due:.0f} <= now {time.time():.0f}).")

    if "status" in body and body["status"] is not None:
        target_status = str(body["status"]).strip().lower()
        if target_status not in ("draft", "scheduled", "cancelled"):
            raise HTTPException(400, f"Invalid target status '{target_status}': must be 'draft', 'scheduled', or 'cancelled'.")
        if p.get("status") == "draft" and target_status == "scheduled":
            target_due = new_due if "due_at" in body else p.get("due_at")
            if not target_due or target_due <= time.time():
                raise HTTPException(400, "Cannot promote a draft to scheduled without a future 'due_at' timestamp.")

    try:
        updated = posting.update_post(pid, body)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return updated


@app.delete("/api/posts/{pid}")
def remove_single_post(pid: str):
    p = posting.get_post(pid)
    if not p:
        raise HTTPException(404, "Post not found")
    if p.get("status") == "posting":
        raise HTTPException(400, "Cannot delete a post while it is currently uploading.")
    try:
        posting.delete_post(pid)
    except ValueError as e:
        raise HTTPException(400, str(e))
    is_external = bool(p.get("status") == "posted" or p.get("native_scheduled"))
    return {
        "ok": True,
        "deleted": pid,
        "external_deleted": False,
        "note": "Post removed from ClipFlow queue and history. External published video was not deleted from the platform." if is_external else "Post removed from ClipFlow."
    }


@app.post("/api/posts/{pid}/publish-now")
@app.post("/api/posts/{pid}/publish_now")
def publish_now_endpoint(pid: str):
    p = posting.get_post(pid)
    if not p:
        raise HTTPException(404, "Post not found")
    if p.get("status") == "posting":
        raise HTTPException(400, "This post is already in the process of uploading.")
    if p.get("status") == "posted":
        raise HTTPException(400, "This post has already been published.")
    if p.get("native_scheduled"):
        raise HTTPException(400, "This video is already scheduled natively on YouTube.")
    try:
        updated = posting.publish_now(pid)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "post": updated}


@app.post("/api/posts/{pid}/{action}")
def post_action(pid: str, action: str):
    handlers = {
        "cancel": posting.cancel,
        "retry": posting.retry,
        "publish_now": posting.publish_now
    }
    if action not in handlers:
        raise HTTPException(404, f"Action '{action}' not recognized")
    p = posting.get_post(pid)
    if not p:
        raise HTTPException(404, "Post not found")
    try:
        handlers[action](pid)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


# ================================================================ post kit generation
@app.get("/api/post-kit")
def post_kit(job: str = "", clip: str = "", platforms: str = ""):
    _need_verified()
    from . import metadata
    jid = job.strip()
    cid = clip.strip()
    plat_list = [p.strip() for p in platforms.split(",") if p.strip()] if platforms else None
    if not jid or not cid:
        raise HTTPException(400, "Missing 'job' or 'clip' parameter")
    job_obj = jobs.get(jid)
    if not job_obj:
        raise HTTPException(404, f"Job '{jid}' not found")
    clip_obj = next((c for c in job_obj.get("clips", []) if c.get("id") == cid), None)
    if not clip_obj:
        raise HTTPException(404, f"Clip '{cid}' not found in job")
    clip_meta = {
        "title": clip_obj.get("title", ""),
        "description": clip_obj.get("description", ""),
        "hashtags": clip_obj.get("hashtags", []),
        "hook": clip_obj.get("hook", ""),
        "creator": job_obj.get("creator", ""),
    }
    kit = metadata.generate_post_kit(clip_meta, platforms=plat_list)
    return {"ok": True, "kit": kit}


@app.post("/api/post-kit")
def post_kit_generate(body: dict = Body(default={})):
    _need_verified()
    from . import metadata
    jid = str(body.get("job", "")).strip()
    cid = str(body.get("clip", "")).strip()
    plat_list = body.get("platforms")
    if isinstance(plat_list, str):
        plat_list = [p.strip() for p in plat_list.split(",") if p.strip()]
    if not jid or not cid:
        raise HTTPException(400, "Missing 'job' or 'clip' parameter")
    job_obj = jobs.get(jid)
    if not job_obj:
        raise HTTPException(404, f"Job '{jid}' not found")
    clip_obj = next((c for c in job_obj.get("clips", []) if c.get("id") == cid), None)
    if not clip_obj:
        raise HTTPException(404, f"Clip '{cid}' not found in job")
    clip_meta = {
        "title": clip_obj.get("title", ""),
        "description": clip_obj.get("description", ""),
        "hashtags": clip_obj.get("hashtags", []),
        "hook": clip_obj.get("hook", ""),
        "creator": job_obj.get("creator", ""),
    }
    kit = metadata.generate_post_kit(clip_meta, platforms=plat_list)
    return {"ok": True, "kit": kit}


# ================================================================ schedule rules
@app.get("/api/schedule-rules")
def schedule_rules_get():
    _need_verified()
    rules = posting.get_schedule_rules(ctx.uid())
    return {"ok": True, "rules": rules}


@app.post("/api/schedule-rules")
def schedule_rules_set(body: dict = Body(...)):
    _need_verified()
    rules = body.get("rules")
    if not isinstance(rules, dict):
        raise HTTPException(400, "Missing 'rules' object")
    posting.set_schedule_rules(ctx.uid(), rules)
    return {"ok": True, "rules": posting.get_schedule_rules(ctx.uid())}


@app.post("/api/alerts/test")
def test_alert():
    if not alerts.configured():
        raise HTTPException(400, "Save a Discord webhook or Telegram details first.")
    auth_problem = None
    try:
        auth.throttle("alert:" + ctx.uid(), 10, 600)
    except auth.AuthError as e:
        auth_problem = str(e)
    if auth_problem:
        raise HTTPException(429, auth_problem)
    problems = alerts.send("ClipFlow: test message. Alerts are working.")
    if problems:
        raise HTTPException(400, "; ".join(problems))
    return {"ok": True}


# ================================================================ admin (only accounts marked as admin in the database)
# The gate above already answers "not found" to everyone else; each route checks again so neither can be forgotten.
def _uid_ok(uid: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_]{6,40}", uid):
        raise HTTPException(404)
    return uid


@app.get("/api/admin/overview")
def admin_overview(request: Request):
    _admin(request)
    return admins.overview()


@app.get("/api/admin/users/{uid}")
def admin_user(request: Request, uid: str):
    _admin(request)
    try:
        return admins.user_detail(_uid_ok(uid))
    except admins.Refused as e:
        raise HTTPException(e.status, str(e))


@app.post("/api/admin/users/{uid}/disabled")
def admin_disable(request: Request, uid: str, body: dict = Body(...)):
    me_ = _admin(request)
    try:
        return admins.set_disabled(me_, _uid_ok(uid), body.get("disabled"))
    except admins.Refused as e:
        raise HTTPException(e.status, str(e))


@app.post("/api/admin/users/{uid}/delete")
def admin_delete_user(request: Request, uid: str, body: dict = Body(...)):
    me_ = _admin(request)
    target = auth.get_user(_uid_ok(uid))
    if not target:
        raise HTTPException(404, "No such account")
    if target.id == me_.id:
        raise HTTPException(400, "You can't delete your own account from here.")
    if str(body.get("confirm") or "").strip().lower() != target.email.lower():
        raise HTTPException(400, "Type the account's email address exactly to confirm.")
    try:
        account.delete_account(target.id)
    except account.Busy as e:
        raise HTTPException(409, str(e))
    with db.engine.begin() as c:
        admins._log(c, me_.id, "delete", target.id, "account deleted")
    return {"ok": True}


def main():
    print(f"\n  ClipFlow is running:  {config.PUBLIC_URL}\n", flush=True)
    if not config.ACCOUNTS and (config.HTTPS or config.HOST not in ("127.0.0.1", "localhost", "::1")):
        print("  Sign-in is off, so anyone who can reach this address can use ClipFlow and its AI key.\n"
              "  On a server other people can reach, set CLIPFLOW_ACCOUNTS=1 in .env.\n", flush=True)
    if config.env("CLIPFLOW_AUTO_RELOAD") == "1":
        # restart by itself whenever the server code changes (pages in web/ never need a restart)
        uvicorn.run("studio.server:app", host=config.HOST, port=config.PORT, log_level="warning", backlog=4096, reload=True,
                    reload_dirs=[str(config.ROOT / "studio")], reload_includes=["*.py"],
                    proxy_headers=bool(config.env("CLIPFLOW_TRUST_PROXY")), forwarded_allow_ips="*")
        return
    uvicorn.run(app, host=config.HOST, port=config.PORT, log_level="warning", backlog=4096,
                proxy_headers=bool(config.env("CLIPFLOW_TRUST_PROXY")), forwarded_allow_ips="*")


if __name__ == "__main__":
    main()
