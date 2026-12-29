# -*- coding: utf-8 -*-
"""Shared request router — path from x-original-path header or query."""
from urllib.parse import urlparse, parse_qs


def effective_path(headers, raw_path):
    """Determine the logical route regardless of Vercel rewrite behavior."""
    # 1) explicit query override (?__path=/api/webhook)
    p = urlparse(raw_path)
    q = parse_qs(p.query)
    if "__path" in q:
        return q["__path"][0].rstrip("/"), q
    # 2) original path preserved by rewrites in some runtimes
    orig = headers.get("x-original-path") or headers.get("X-Original-Path")
    if orig:
        return urlparse(orig).path.rstrip("/"), q
    # 3) Vercel forwards rewritten destination path: /api/index/<rest>
    path = p.path.rstrip("/")
    if path.startswith("/api/index/"):
        return "/api/" + path[len("/api/index/"):], q
    return path, q