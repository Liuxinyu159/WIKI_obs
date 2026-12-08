#!/usr/bin/env python3
"""Local LLM Wiki + Obsidian Hybrid Search & Maintenance Engine.

Zero-dependency Python 3.11+ standard-library implementation featuring:
- Incremental SQLite FTS5 (CJK-aware BM25) + Vector hybrid indexing (RRF fusion)
- Multi-provider Embedding adapters: local (offline), ollama, openai-compatible, gemini
- Multi-provider LLM adapters for standalone `ask`: ollama, openai-compatible, gemini, anthropic
- Vault health linting (broken wikilinks, orphans, frontmatter, index drift, uningested raw)
"""

from __future__ import annotations

import argparse
import array
import datetime as dt
import hashlib
import json
import math
import os
import re
import socket
import sqlite3
import sys
import tomllib
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"

# Regex patterns
FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)
FENCED_CODE_RE = re.compile(r"```.*?```|~~~.*?~~~", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
WIKILINK_RE = re.compile(r"(!)?\[\[([^\[\]\n]+)\]\]")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
CJK_RUN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")
ASCII_WORD_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_\-\.]*")

REQUIRED_WIKI_FIELDS = ("type", "tags", "updated")


# ---------------------------------------------------------------------------
# Configuration & Environment
# ---------------------------------------------------------------------------


def load_dotenv(env_path: Path) -> None:
    """Load simple KEY=VALUE lines from .env without overriding existing env vars."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def load_config(vault_root: Path) -> dict[str, Any]:
    cfg_path = vault_root / ".llm-wiki" / "config.toml"
    if not cfg_path.exists():
        raise FileNotFoundError(f"配置文件不存在: {cfg_path}")
    with cfg_path.open("rb") as f:
        return tomllib.load(f)


# ---------------------------------------------------------------------------
# Markdown / Frontmatter / Wikilink Parsing
# ---------------------------------------------------------------------------


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Parse lightweight YAML frontmatter into a Python dict and return (meta, body)."""
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}, text

    raw_yaml = m.group(1)
    body = text[m.end() :]
    meta: dict[str, Any] = {}
    current_list_key: str | None = None

    for line in raw_yaml.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        list_item = re.match(r"^\s*-\s+(.*)$", line)
        if list_item and current_list_key is not None:
            val = _clean_scalar(list_item.group(1))
            meta.setdefault(current_list_key, []).append(val)
            continue

        kv = re.match(r"^([A-Za-z0-9_\-]+)\s*:\s*(.*)$", line)
        if not kv:
            current_list_key = None
            continue
        key = kv.group(1).strip()
        val_str = kv.group(2).strip()
        if not val_str:
            meta[key] = []
            current_list_key = key
        elif val_str.startswith("[") and val_str.endswith("]"):
            inner = val_str[1:-1].strip()
            if not inner:
                meta[key] = []
            else:
                meta[key] = [_clean_scalar(p) for p in _split_inline_list(inner)]
            current_list_key = None
        else:
            meta[key] = _clean_scalar(val_str)
            current_list_key = None

    return meta, body


def _split_inline_list(text: str) -> list[str]:
    items: list[str] = []
    buf: list[str] = []
    in_quote: str | None = None
    for ch in text:
        if ch in ('"', "'"):
            if in_quote == ch:
                in_quote = None
            elif in_quote is None:
                in_quote = ch
            buf.append(ch)
        elif ch == "," and in_quote is None:
            items.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if buf:
        items.append("".join(buf).strip())
    return [i for i in items if i]


def _clean_scalar(val: str) -> str:
    val = val.strip()
    if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
        return val[1:-1]
    return val


def strip_code_blocks(text: str) -> str:
    text = FENCED_CODE_RE.sub("", text)
    text = INLINE_CODE_RE.sub("", text)
    return text


def extract_wikilinks(text: str, include_embeds: bool = False) -> list[str]:
    """Extract normalized wikilink targets (ignoring code blocks, aliases, and headings)."""
    cleaned = strip_code_blocks(text)
    targets: list[str] = []
    for is_embed, raw_target in WIKILINK_RE.findall(cleaned):
        if is_embed and not include_embeds:
            continue
        # Strip alias `target|alias` and heading `target#heading`
        target = raw_target.split("|", 1)[0].split("#", 1)[0].strip()
        if target:
            targets.append(target)
    return targets


def chunk_markdown(
    body: str,
    title: str,
    max_chars: int = 900,
    overlap_chars: int = 120,
) -> list[tuple[str, str]]:
    """Split markdown into heading-aware chunks [(heading_path, text), ...]."""
    lines = body.splitlines()
    sections: list[tuple[str, str]] = []
    heading_stack: list[tuple[int, str]] = []
    buf: list[str] = []

    def current_heading() -> str:
        if not heading_stack:
            return title
        return " > ".join(h for _, h in heading_stack)

    def flush() -> None:
        content = "\n".join(buf).strip()
        if content:
            sections.append((current_heading(), content))
        buf.clear()

    in_code = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_code = not in_code
            buf.append(line)
            continue
        if not in_code:
            hm = HEADING_RE.match(line)
            if hm:
                flush()
                level = len(hm.group(1))
                htext = hm.group(2).strip()
                while heading_stack and heading_stack[-1][0] >= level:
                    heading_stack.pop()
                heading_stack.append((level, htext))
                continue
        buf.append(line)
    flush()

    if not sections:
        return [(title, title)]

    chunks: list[tuple[str, str]] = []
    for heading, sec_text in sections:
        if len(sec_text) <= max_chars:
            chunks.append((heading, sec_text))
            continue
        start = 0
        while start < len(sec_text):
            end = min(len(sec_text), start + max_chars)
            if end < len(sec_text):
                # Try to break cleanly at paragraph or sentence boundary
                split_at = sec_text.rfind("\n\n", start + max_chars // 2, end)
                if split_at == -1:
                    split_at = sec_text.rfind("\n", start + max_chars // 2, end)
                if split_at != -1 and split_at > start:
                    end = split_at
            part = sec_text[start:end].strip()
            if part:
                chunks.append((heading, part))
            if end >= len(sec_text):
                break
            start = max(start + 1, end - overlap_chars)

    return chunks


# ---------------------------------------------------------------------------
# CJK-Aware Tokenization & Local Feature-Hashing Embeddings
# ---------------------------------------------------------------------------


def tokenize_for_fts(text: str) -> str:
    """Produce space-separated tokens for SQLite FTS5 supporting Chinese + English."""
    tokens: list[str] = []
    for w in ASCII_WORD_RE.findall(text):
        tokens.append(w.lower())
    for run in CJK_RUN_RE.findall(text):
        n = len(run)
        if n == 1:
            tokens.append(run)
        else:
            for i in range(n - 1):
                tokens.append(run[i : i + 2])
            for ch in run:
                tokens.append(ch)
    return " ".join(tokens)


def build_fts_query(query: str) -> str:
    """Build a safe SQLite FTS5 query string from arbitrary user input."""
    terms: list[str] = []
    for w in ASCII_WORD_RE.findall(query):
        terms.append(f'"{w.lower()}"')
    for run in CJK_RUN_RE.findall(query):
        if len(run) == 1:
            terms.append(f'"{run}"')
        else:
            for i in range(len(run) - 1):
                terms.append(f'"{run[i : i + 2]}"')
    if not terms:
        return ""
    # Deduplicate while preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for t in terms:
        if t not in seen:
            seen.add(t)
            unique.append(t)
    return " OR ".join(unique)


def local_hash_embed(text: str, dims: int = 256) -> list[float]:
    """Deterministic zero-dependency L2-normalized feature-hashing vector."""
    vec = [0.0] * dims
    features: list[tuple[str, float]] = []

    for w in ASCII_WORD_RE.findall(text.lower()):
        features.append((f"w:{w}", 1.5))
        if len(w) >= 4:
            for i in range(len(w) - 2):
                features.append((f"g:{w[i:i+3]}", 0.5))

    for run in CJK_RUN_RE.findall(text):
        for i in range(len(run) - 1):
            features.append((f"c2:{run[i:i+2]}", 1.5))
        for i in range(len(run) - 2):
            features.append((f"c3:{run[i:i+3]}", 1.2))
        for ch in run:
            features.append((f"c1:{ch}", 0.4))

    for feat, weight in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest[:4], "little")
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[h % dims] += sign * weight

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def pack_vector(vec: list[float]) -> bytes:
    arr = array.array("f", vec)
    return arr.tobytes()


def unpack_vector(blob: bytes) -> array.array:
    arr = array.array("f")
    arr.frombytes(blob)
    return arr


def cosine_similarity(a: list[float] | array.array, b: list[float] | array.array) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b):
        dot += x * y
        na += x * x
        nb += y * y
    denom = math.sqrt(na) * math.sqrt(nb)
    return dot / denom if denom > 0 else 0.0


# ---------------------------------------------------------------------------
# HTTP & Multi-Provider Embedding / LLM Clients
# ---------------------------------------------------------------------------


def http_post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str] | None = None,
    timeout: int = 60,
) -> dict[str, Any]:
    req_headers = {"Content-Type": "application/json", "User-Agent": "llm-wiki-cli/1.0"}
    if headers:
        req_headers.update(headers)
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=req_headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} from {url}: {body[:400]}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"无法连接到 {url}: {e.reason}") from e


class EmbeddingClient:
    def __init__(self, cfg: dict[str, Any]):
        emb_cfg = cfg.get("embedding", {})
        self.configured_provider = emb_cfg.get("provider", "local").lower()
        self.fallback_to_local = bool(emb_cfg.get("fallback_to_local", True))
        self.emb_cfg = emb_cfg
        self.active_provider = self.configured_provider
        self.active_model = self._resolve_model_name(self.configured_provider)
        self._warned_fallback = False

    def _resolve_model_name(self, provider: str) -> str:
        if provider == "local":
            dims = int(self.emb_cfg.get("local", {}).get("dimensions", 256))
            return f"local-hash-{dims}d"
        return str(self.emb_cfg.get(provider, {}).get("model", "unknown"))

    def embed_one(self, text: str) -> list[float]:
        return self.embed_batch([text])[0]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if self.active_provider == "local":
            dims = int(self.emb_cfg.get("local", {}).get("dimensions", 256))
            return [local_hash_embed(t, dims) for t in texts]

        try:
            if self.active_provider == "ollama":
                return self._embed_ollama(texts)
            if self.active_provider == "openai":
                return self._embed_openai(texts)
            if self.active_provider == "gemini":
                return self._embed_gemini(texts)
            raise ValueError(f"不支持的 embedding provider: {self.active_provider}")
        except Exception as e:
            if self.fallback_to_local:
                if not self._warned_fallback:
                    print(
                        f"[WARN] Embedding 后端 `{self.active_provider}` 调用失败 ({e})，已自动回退到离线 `local` 向量模式。",
                        file=sys.stderr,
                    )
                    self._warned_fallback = True
                self.active_provider = "local"
                self.active_model = self._resolve_model_name("local")
                dims = int(self.emb_cfg.get("local", {}).get("dimensions", 256))
                return [local_hash_embed(t, dims) for t in texts]
            raise

    def _embed_ollama(self, texts: list[str]) -> list[list[float]]:
        oc = self.emb_cfg["ollama"]
        base = oc["base_url"].rstrip("/")
        model = oc["model"]
        timeout = int(oc.get("timeout", 60))
        try:
            resp = http_post_json(
                f"{base}/api/embed",
                {"model": model, "input": texts},
                timeout=timeout,
            )
            if "embeddings" in resp:
                return resp["embeddings"]
        except RuntimeError:
            pass
        # Fallback to legacy Ollama /api/embeddings
        out: list[list[float]] = []
        for t in texts:
            resp = http_post_json(
                f"{base}/api/embeddings",
                {"model": model, "prompt": t},
                timeout=timeout,
            )
            out.append(resp["embedding"])
        return out

    def _embed_openai(self, texts: list[str]) -> list[list[float]]:
        oc = self.emb_cfg["openai"]
        base = oc["base_url"].rstrip("/")
        model = oc["model"]
        timeout = int(oc.get("timeout", 60))
        api_key = os.environ.get(oc.get("api_key_env", "OPENAI_API_KEY"), "")
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        resp = http_post_json(
            f"{base}/embeddings",
            {"model": model, "input": texts},
            headers=headers,
            timeout=timeout,
        )
        data = sorted(resp["data"], key=lambda x: x["index"])
        return [item["embedding"] for item in data]

    def _embed_gemini(self, texts: list[str]) -> list[list[float]]:
        gc = self.emb_cfg["gemini"]
        base = gc["base_url"].rstrip("/")
        model = gc["model"]
        timeout = int(gc.get("timeout", 60))
        api_key = os.environ.get(gc.get("api_key_env", "GEMINI_API_KEY"), "")
        if not api_key:
            raise RuntimeError("未设置 GEMINI_API_KEY 环境变量")
        out: list[list[float]] = []
        url = f"{base}/models/{model}:embedContent?key={api_key}"
        for t in texts:
            resp = http_post_json(
                url,
                {"content": {"parts": [{"text": t}]}},
                timeout=timeout,
            )
            out.append(resp["embedding"]["values"])
        return out


class LLMClient:
    def __init__(self, cfg: dict[str, Any]):
        llm_cfg = cfg.get("llm", {})
        self.provider = llm_cfg.get("provider", "ollama").lower()
        self.temperature = float(llm_cfg.get("temperature", 0.2))
        self.max_tokens = int(llm_cfg.get("max_tokens", 2048))
        self.llm_cfg = llm_cfg

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        if self.provider == "ollama":
            oc = self.llm_cfg["ollama"]
            base = oc["base_url"].rstrip("/")
            resp = http_post_json(
                f"{base}/api/chat",
                {
                    "model": oc["model"],
                    "stream": False,
                    "options": {"temperature": self.temperature},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=int(oc.get("timeout", 120)),
            )
            return resp["message"]["content"]

        if self.provider == "openai":
            oc = self.llm_cfg["openai"]
            base = oc["base_url"].rstrip("/")
            api_key = os.environ.get(oc.get("api_key_env", "OPENAI_API_KEY"), "")
            headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
            resp = http_post_json(
                f"{base}/chat/completions",
                {
                    "model": oc["model"],
                    "temperature": self.temperature,
                    "max_tokens": self.max_tokens,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                headers=headers,
                timeout=int(oc.get("timeout", 120)),
            )
            return resp["choices"][0]["message"]["content"]

        if self.provider == "gemini":
            gc = self.llm_cfg["gemini"]
            base = gc["base_url"].rstrip("/")
            api_key = os.environ.get(gc.get("api_key_env", "GEMINI_API_KEY"), "")
            if not api_key:
                raise RuntimeError("未设置 GEMINI_API_KEY 环境变量")
            url = f"{base}/models/{gc['model']}:generateContent?key={api_key}"
            resp = http_post_json(
                url,
                {
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {
                        "temperature": self.temperature,
                        "maxOutputTokens": self.max_tokens,
                    },
                },
                timeout=int(gc.get("timeout", 120)),
            )
            return resp["candidates"][0]["content"]["parts"][0]["text"]

        if self.provider == "anthropic":
            ac = self.llm_cfg["anthropic"]
            base = ac["base_url"].rstrip("/")
            api_key = os.environ.get(ac.get("api_key_env", "ANTHROPIC_API_KEY"), "")
            if not api_key:
                raise RuntimeError("未设置 ANTHROPIC_API_KEY 环境变量")
            resp = http_post_json(
                f"{base}/messages",
                {
                    "model": ac["model"],
                    "max_tokens": self.max_tokens,
                    "temperature": self.temperature,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                },
                headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
                timeout=int(ac.get("timeout", 120)),
            )
            parts = [b["text"] for b in resp.get("content", []) if b.get("type") == "text"]
            return "\n".join(parts)

        raise ValueError(f"不支持的 llm provider: {self.provider}")


# ---------------------------------------------------------------------------
# Vault Discovery & SQLite Storage
# ---------------------------------------------------------------------------


def discover_markdown_files(vault_root: Path, cfg: dict[str, Any]) -> list[tuple[Path, str, str]]:
    """Return list of (abs_path, posix_rel_path, scope) for wiki/ and raw/ markdown files."""
    vault_cfg = cfg["vault"]
    raw_dir = vault_cfg.get("raw_dir", "raw").strip("/")
    wiki_dir = vault_cfg.get("wiki_dir", "wiki").strip("/")
    ignore_dirs = set(vault_cfg.get("ignore_dirs", []))

    results: list[tuple[Path, str, str]] = []
    for scope_name, sub in (("wiki", wiki_dir), ("raw", raw_dir)):
        base = vault_root / sub
        if not base.exists():
            continue
        for p in sorted(base.rglob("*.md")):
            rel = p.relative_to(vault_root)
            if any(part in ignore_dirs for part in rel.parts):
                continue
            results.append((p, rel.as_posix(), scope_name))
    return results


def init_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rel_path TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            scope TEXT NOT NULL,
            doc_type TEXT NOT NULL,
            tags_json TEXT NOT NULL,
            frontmatter_json TEXT NOT NULL,
            links_json TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            mtime REAL NOT NULL,
            indexed_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doc_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            chunk_index INTEGER NOT NULL,
            heading TEXT NOT NULL,
            content TEXT NOT NULL,
            tokenized_content TEXT NOT NULL,
            embedding BLOB NOT NULL,
            embedding_model TEXT NOT NULL
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
            title,
            heading,
            tags,
            tokenized_content,
            tokenize = 'unicode61'
        );
        """
    )
    return conn


def get_meta(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def cmd_index(vault_root: Path, cfg: dict[str, Any], full: bool = False) -> None:
    db_path = vault_root / cfg["indexing"]["db_path"]
    conn = init_db(db_path)
    emb_client = EmbeddingClient(cfg)

    prev_model = get_meta(conn, "embedding_model")
    if prev_model and prev_model != emb_client.active_model and not full:
        print(
            f"[INFO] 检测到 Embedding 模型变更 ({prev_model} -> {emb_client.active_model})，将自动执行全量重建。"
        )
        full = True

    if full:
        conn.execute("DELETE FROM chunks_fts")
        conn.execute("DELETE FROM chunks")
        conn.execute("DELETE FROM documents")
        conn.commit()

    files = discover_markdown_files(vault_root, cfg)
    current_paths = {rel for _, rel, _ in files}

    existing_rows = {
        r["rel_path"]: (r["id"], r["content_hash"])
        for r in conn.execute("SELECT id, rel_path, content_hash FROM documents").fetchall()
    }

    # Remove deleted files
    removed = 0
    for old_rel, (doc_id, _) in existing_rows.items():
        if old_rel not in current_paths:
            chunk_ids = [
                r["id"] for r in conn.execute("SELECT id FROM chunks WHERE doc_id = ?", (doc_id,)).fetchall()
            ]
            for cid in chunk_ids:
                conn.execute("DELETE FROM chunks_fts WHERE rowid = ?", (cid,))
            conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
            removed += 1

    max_chars = int(cfg["indexing"].get("chunk_max_chars", 900))
    overlap = int(cfg["indexing"].get("chunk_overlap_chars", 120))
    now_iso = dt.datetime.now().isoformat(timespec="seconds")

    updated = 0
    skipped = 0
    total_chunks = 0

    for abs_path, rel_path, scope in files:
        raw_text = abs_path.read_text(encoding="utf-8")
        content_hash = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()

        if not full and rel_path in existing_rows and existing_rows[rel_path][1] == content_hash:
            skipped += 1
            continue

        # Delete previous version if exists
        if rel_path in existing_rows:
            old_id = existing_rows[rel_path][0]
            chunk_ids = [
                r["id"] for r in conn.execute("SELECT id FROM chunks WHERE doc_id = ?", (old_id,)).fetchall()
            ]
            for cid in chunk_ids:
                conn.execute("DELETE FROM chunks_fts WHERE rowid = ?", (cid,))
            conn.execute("DELETE FROM documents WHERE id = ?", (old_id,))

        meta, body = parse_frontmatter(raw_text)
        title = str(meta.get("title") or abs_path.stem)
        doc_type = str(meta.get("type") or ("raw" if scope == "raw" else _infer_wiki_type(rel_path)))
        tags = meta.get("tags", [])
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        links = extract_wikilinks(raw_text, include_embeds=False)

        cur = conn.execute(
            """
            INSERT INTO documents(
                rel_path, title, scope, doc_type, tags_json, frontmatter_json,
                links_json, content_hash, mtime, indexed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rel_path,
                title,
                scope,
                doc_type,
                json.dumps(tags, ensure_ascii=False),
                json.dumps(meta, ensure_ascii=False),
                json.dumps(links, ensure_ascii=False),
                content_hash,
                abs_path.stat().st_mtime,
                now_iso,
            ),
        )
        doc_id = cur.lastrowid

        chunks = chunk_markdown(body, title=title, max_chars=max_chars, overlap_chars=overlap)
        embed_inputs = [f"{content}\n{content}\n{title} {heading}" for heading, content in chunks]
        vectors = emb_client.embed_batch(embed_inputs)

        tags_tok = tokenize_for_fts(" ".join(tags))
        title_tok = tokenize_for_fts(title)

        for idx, ((heading, content), vec) in enumerate(zip(chunks, vectors)):
            tok_content = tokenize_for_fts(content)
            tok_heading = tokenize_for_fts(heading)
            c_cur = conn.execute(
                """
                INSERT INTO chunks(
                    doc_id, chunk_index, heading, content, tokenized_content, embedding, embedding_model
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc_id,
                    idx,
                    heading,
                    content,
                    tok_content,
                    pack_vector(vec),
                    emb_client.active_model,
                ),
            )
            chunk_rowid = c_cur.lastrowid
            conn.execute(
                """
                INSERT INTO chunks_fts(rowid, title, heading, tags, tokenized_content)
                VALUES (?, ?, ?, ?, ?)
                """,
                (chunk_rowid, title_tok, tok_heading, tags_tok, tok_content),
            )
            total_chunks += 1

        updated += 1

    set_meta(conn, "schema_version", SCHEMA_VERSION)
    set_meta(conn, "embedding_provider", emb_client.active_provider)
    set_meta(conn, "embedding_model", emb_client.active_model)
    set_meta(conn, "indexed_at", now_iso)
    conn.commit()

    doc_count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    chunk_count = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    conn.close()

    print(
        f"索引更新完成 | 新增/更新: {updated} 篇 | 跳过未变: {skipped} 篇 | 清理删除: {removed} 篇\n"
        f"当前索引总量: {doc_count} 篇文档, {chunk_count} 个语义分块 | "
        f"Embedding: {emb_client.active_provider} ({emb_client.active_model})"
    )


def _infer_wiki_type(rel_path: str) -> str:
    parts = rel_path.split("/")
    if len(parts) >= 2:
        folder = parts[1]
        mapping = {
            "concepts": "concept",
            "entities": "entity",
            "topics": "topic",
            "qa": "qa",
        }
        if folder in mapping:
            return mapping[folder]
    if rel_path.endswith("index.md"):
        return "index"
    if rel_path.endswith("log.md"):
        return "log"
    return "wiki"


def run_hybrid_search(
    vault_root: Path,
    cfg: dict[str, Any],
    query: str,
    top_k: int = 8,
    scope: str = "all",
    mode: str = "hybrid",
) -> list[dict[str, Any]]:
    db_path = vault_root / cfg["indexing"]["db_path"]
    if not db_path.exists():
        cmd_index(vault_root, cfg, full=False)

    conn = init_db(db_path)
    idx_cfg = cfg["indexing"]
    fts_weight = float(idx_cfg.get("fts_weight", 0.55))
    vec_weight = float(idx_cfg.get("vector_weight", 0.45))
    rrf_k = int(idx_cfg.get("rrf_k", 60))
    wiki_boost = float(idx_cfg.get("wiki_boost", 1.15))

    scope_clause = ""
    scope_params: list[Any] = []
    if scope in ("wiki", "raw"):
        scope_clause = "AND d.scope = ?"
        scope_params.append(scope)

    # 1. FTS5 BM25 search
    fts_ranks: dict[int, tuple[int, float]] = {}
    if mode in ("hybrid", "fts"):
        fts_q = build_fts_query(query)
        if fts_q:
            rows = conn.execute(
                f"""
                SELECT c.id AS chunk_id, bm25(chunks_fts, 4.0, 2.5, 2.0, 1.0) AS bm25_score
                FROM chunks_fts
                JOIN chunks c ON c.id = chunks_fts.rowid
                JOIN documents d ON d.id = c.doc_id
                WHERE chunks_fts MATCH ? {scope_clause}
                ORDER BY bm25_score ASC
                LIMIT ?
                """,
                [fts_q, *scope_params, max(top_k * 4, 30)],
            ).fetchall()
            for rank, row in enumerate(rows, start=1):
                fts_ranks[row["chunk_id"]] = (rank, float(row["bm25_score"]))

    # 2. Vector similarity search
    vec_ranks: dict[int, tuple[int, float]] = {}
    if mode in ("hybrid", "vector"):
        emb_client = EmbeddingClient(cfg)
        db_model = get_meta(conn, "embedding_model")
        if db_model and db_model.startswith("local-hash-") and emb_client.active_provider != "local":
            # Align query vector with existing index model if index was built locally
            emb_client.active_provider = "local"
            emb_client.active_model = db_model
        q_vec = emb_client.embed_one(query)

        rows = conn.execute(
            f"""
            SELECT c.id AS chunk_id, c.embedding, c.embedding_model
            FROM chunks c
            JOIN documents d ON d.id = c.doc_id
            WHERE 1=1 {scope_clause}
            """,
            scope_params,
        ).fetchall()

        scored: list[tuple[int, float]] = []
        for row in rows:
            c_vec = unpack_vector(row["embedding"])
            if len(c_vec) != len(q_vec):
                continue
            sim = cosine_similarity(q_vec, c_vec)
            if sim > 0.0:
                scored.append((row["chunk_id"], sim))
        scored.sort(key=lambda x: x[1], reverse=True)
        for rank, (cid, sim) in enumerate(scored[: max(top_k * 4, 30)], start=1):
            vec_ranks[cid] = (rank, sim)

    candidate_ids = set(fts_ranks.keys()) | set(vec_ranks.keys())
    if not candidate_ids:
        conn.close()
        return []

    placeholders = ",".join("?" for _ in candidate_ids)
    chunk_rows = conn.execute(
        f"""
        SELECT c.id AS chunk_id, c.heading, c.content, c.chunk_index,
               d.rel_path, d.title, d.scope, d.doc_type, d.tags_json
        FROM chunks c
        JOIN documents d ON d.id = c.doc_id
        WHERE c.id IN ({placeholders})
        """,
        list(candidate_ids),
    ).fetchall()
    conn.close()

    results: list[dict[str, Any]] = []
    for row in chunk_rows:
        cid = row["chunk_id"]
        score = 0.0
        fts_info = fts_ranks.get(cid)
        vec_info = vec_ranks.get(cid)
        if fts_info is not None:
            score += (1.0 if mode == "fts" else fts_weight) / (rrf_k + fts_info[0])
        if vec_info is not None:
            score += (1.0 if mode == "vector" else vec_weight) / (rrf_k + vec_info[0])
        if scope == "all" and row["scope"] == "wiki":
            score *= wiki_boost

        results.append(
            {
                "rel_path": row["rel_path"],
                "title": row["title"],
                "scope": row["scope"],
                "doc_type": row["doc_type"],
                "tags": json.loads(row["tags_json"]),
                "heading": row["heading"],
                "chunk_index": row["chunk_index"],
                "score": round(score, 6),
                "fts_rank": fts_info[0] if fts_info else None,
                "vec_sim": round(vec_info[1], 4) if vec_info else None,
                "excerpt": row["content"].strip(),
            }
        )

    results.sort(key=lambda x: x["score"], reverse=True)
    diversified: list[dict[str, Any]] = []
    per_doc_counts: dict[str, int] = {}
    for item in results:
        doc_key = item["rel_path"]
        if per_doc_counts.get(doc_key, 0) >= 2:
            continue
        per_doc_counts[doc_key] = per_doc_counts.get(doc_key, 0) + 1
        diversified.append(item)
        if len(diversified) >= top_k:
            break
    return diversified


def cmd_search(
    vault_root: Path,
    cfg: dict[str, Any],
    query: str,
    top_k: int,
    scope: str,
    mode: str,
    as_json: bool,
) -> None:
    hits = run_hybrid_search(vault_root, cfg, query=query, top_k=top_k, scope=scope, mode=mode)
    if as_json:
        print(json.dumps({"query": query, "scope": scope, "mode": mode, "results": hits}, ensure_ascii=False, indent=2))
        return

    if not hits:
        print(f"未找到与 `{query}` 相关的结果。")
        return

    print(f"### 检索结果：`{query}`（mode={mode}, scope={scope}, top={len(hits)}）\n")
    for i, h in enumerate(hits, start=1):
        tags_str = ", ".join(h["tags"]) if h["tags"] else "-"
        snippet = h["excerpt"].replace("\r\n", "\n")
        if len(snippet) > 320:
            snippet = snippet[:320].rstrip() + "..."
        print(
            f"{i}. **[[{h['title']}]]** (`{h['rel_path']}` | {h['scope']}/{h['doc_type']} | "
            f"score={h['score']} | fts=#{h['fts_rank']} | vec={h['vec_sim']})\n"
            f"   - 章节: `{h['heading']}` | 标签: `{tags_str}`\n"
            f"   > {snippet.replace(chr(10), chr(10) + '   > ')}\n"
        )


def cmd_lint(vault_root: Path, cfg: dict[str, Any], as_json: bool) -> None:
    files = discover_markdown_files(vault_root, cfg)
    wiki_dir = cfg["vault"].get("wiki_dir", "wiki").strip("/")
    index_rel = cfg["vault"].get("index_file", "wiki/index.md").strip("/")
    log_rel = cfg["vault"].get("log_file", "wiki/log.md").strip("/")

    # Build lookup sets for Obsidian shortest-path / full-path wikilink resolution
    stem_to_paths: dict[str, list[str]] = {}
    all_rel_no_ext: set[str] = set()
    all_files_any: set[str] = set()

    for p in vault_root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(vault_root).as_posix()
            if any(part.startswith(".") for part in Path(rel).parts):
                continue
            all_files_any.add(rel.lower())
            all_files_any.add(p.name.lower())
            if p.suffix.lower() == ".md":
                stem_to_paths.setdefault(p.stem.lower(), []).append(rel)
                all_rel_no_ext.add(rel[:-3].lower())

    broken_links: list[dict[str, str]] = []
    missing_frontmatter: list[dict[str, Any]] = []
    inbound_counts: dict[str, int] = {rel: 0 for _, rel, scope in files if scope == "wiki"}
    referenced_raw: set[str] = set()
    index_links: set[str] = set()

    for abs_path, rel_path, scope in files:
        text = abs_path.read_text(encoding="utf-8")
        meta, _ = parse_frontmatter(text)
        links = extract_wikilinks(text, include_embeds=False)

        # Frontmatter check for wiki pages (excluding index.md & log.md)
        if scope == "wiki" and rel_path not in (index_rel, log_rel):
            missing = [k for k in REQUIRED_WIKI_FIELDS if not meta.get(k)]
            if missing:
                missing_frontmatter.append({"file": rel_path, "missing_fields": missing})

        # Track sources references from wiki pages / log.md
        if scope == "wiki":
            for t in links:
                resolved = _resolve_target(t, stem_to_paths, all_rel_no_ext)
                if resolved and resolved.startswith(cfg["vault"].get("raw_dir", "raw").strip("/") + "/"):
                    referenced_raw.add(resolved)
            sources = meta.get("sources", [])
            if isinstance(sources, str):
                sources = [sources]
            for s in sources:
                for t in extract_wikilinks(str(s), include_embeds=False) or [str(s)]:
                    resolved = _resolve_target(t, stem_to_paths, all_rel_no_ext)
                    if resolved:
                        referenced_raw.add(resolved)

        for target in links:
            resolved = _resolve_target(target, stem_to_paths, all_rel_no_ext)
            if resolved is None:
                # Also allow direct file link (e.g., attachments/foo.pdf)
                if target.lower() not in all_files_any:
                    broken_links.append({"source": rel_path, "target": target})
            else:
                if rel_path == index_rel:
                    index_links.add(resolved)
                if resolved in inbound_counts and resolved != rel_path and rel_path not in (index_rel, log_rel):
                    inbound_counts[resolved] += 1

    # Orphan wiki pages (excluding index.md, log.md, topics/)
    orphans = [
        rel
        for rel, count in inbound_counts.items()
        if count == 0 and rel not in (index_rel, log_rel) and not rel.startswith(f"{wiki_dir}/topics/")
    ]

    # Index drift: wiki pages missing from wiki/index.md
    wiki_content_pages = {
        rel for _, rel, scope in files if scope == "wiki" and rel not in (index_rel, log_rel)
    }
    missing_from_index = sorted(wiki_content_pages - index_links)

    # Unprocessed raw files
    raw_files = sorted(rel for _, rel, scope in files if scope == "raw")
    uningested_raw = [r for r in raw_files if r not in referenced_raw]

    # Stale index check
    stale_files: list[str] = []
    db_path = vault_root / cfg["indexing"]["db_path"]
    if not db_path.exists():
        stale_files = [rel for _, rel, _ in files]
    else:
        conn = init_db(db_path)
        db_hashes = {
            r["rel_path"]: r["content_hash"]
            for r in conn.execute("SELECT rel_path, content_hash FROM documents").fetchall()
        }
        conn.close()
        for abs_path, rel_path, _ in files:
            h = hashlib.sha256(abs_path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
            if db_hashes.get(rel_path) != h:
                stale_files.append(rel_path)

    report = {
        "broken_links": broken_links,
        "orphan_wiki_pages": sorted(orphans),
        "missing_frontmatter": missing_frontmatter,
        "missing_from_index": missing_from_index,
        "uningested_raw_files": uningested_raw,
        "stale_index_files": stale_files,
    }

    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    print("## 知识库健康巡检报告 (Lint)\n")
    _print_lint_section("1. 断链 (Broken Wikilinks)", [f"`{x['source']}` -> `[[{x['target']}]]`" for x in broken_links])
    _print_lint_section("2. 孤儿 Wiki 页面 (无其他正文入链)", [f"`{x}`" for x in sorted(orphans)])
    _print_lint_section(
        "3. 缺失规范 Frontmatter 字段",
        [f"`{x['file']}` 缺少: {', '.join(x['missing_fields'])}" for x in missing_frontmatter],
    )
    _print_lint_section("4. 未登记在 wiki/index.md 的页面", [f"`{x}`" for x in missing_from_index])
    _print_lint_section("5. 待摄入编译的 raw/ 原始资料", [f"`{x}`" for x in uningested_raw])
    _print_lint_section("6. 尚未同步到混合检索索引的文件", [f"`{x}`" for x in stale_files])


def _resolve_target(target: str, stem_to_paths: dict[str, list[str]], all_rel_no_ext: set[str]) -> str | None:
    norm = target.replace("\\", "/").strip()
    if norm.lower().endswith(".md"):
        norm = norm[:-3]
    low = norm.lower()
    if low in all_rel_no_ext:
        return f"{norm}.md"
    # Case-insensitive full path match
    for rel_no_ext in all_rel_no_ext:
        if rel_no_ext == low:
            return f"{rel_no_ext}.md"
    # Shortest-name match by stem
    stem = Path(norm).name.lower()
    matches = stem_to_paths.get(stem)
    if matches:
        return matches[0]
    return None


def _print_lint_section(title: str, items: list[str]) -> None:
    status = "OK" if not items else f"{len(items)} 项"
    print(f"### {title} [{status}]")
    if not items:
        print("- 无异常\n")
    else:
        for item in items:
            print(f"- {item}")
        print()


def cmd_stats(vault_root: Path, cfg: dict[str, Any]) -> None:
    files = discover_markdown_files(vault_root, cfg)
    counts = {"raw": 0, "concepts": 0, "entities": 0, "topics": 0, "qa": 0, "other_wiki": 0}
    total_links = 0
    for abs_path, rel_path, scope in files:
        text = abs_path.read_text(encoding="utf-8")
        total_links += len(extract_wikilinks(text))
        if scope == "raw":
            counts["raw"] += 1
        else:
            t = _infer_wiki_type(rel_path)
            if t == "concept":
                counts["concepts"] += 1
            elif t == "entity":
                counts["entities"] += 1
            elif t == "topic":
                counts["topics"] += 1
            elif t == "qa":
                counts["qa"] += 1
            else:
                counts["other_wiki"] += 1

    db_path = vault_root / cfg["indexing"]["db_path"]
    if db_path.exists():
        conn = init_db(db_path)
        db_docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        db_chunks = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        emb_p = get_meta(conn, "embedding_provider", "-")
        emb_m = get_meta(conn, "embedding_model", "-")
        indexed_at = get_meta(conn, "indexed_at", "-")
        conn.close()
        idx_summary = f"{db_docs} 篇 / {db_chunks} 分块 | {emb_p} ({emb_m}) | 更新于 {indexed_at}"
    else:
        idx_summary = "尚未建立索引（运行 index 命令初始化）"

    print("## Vault 统计概览\n")
    print(f"- Vault 路径: `{vault_root}`")
    print(f"- 原始资料 (`raw/`): {counts['raw']} 篇")
    print(
        f"- 编译知识 (`wiki/`): 概念 {counts['concepts']} | 实体 {counts['entities']} | "
        f"主题综述 {counts['topics']} | 问答沉淀 {counts['qa']} | 导航/其他 {counts['other_wiki']}"
    )
    print(f"- 双向链接总数: {total_links}")
    print(f"- 本地混合索引: {idx_summary}")
    print(
        f"- 当前配置后端: Embedding=`{cfg['embedding']['provider']}` | LLM=`{cfg['llm']['provider']}`"
    )


def cmd_ask(
    vault_root: Path,
    cfg: dict[str, Any],
    question: str,
    top_k: int,
    scope: str,
    save: bool,
) -> None:
    hits = run_hybrid_search(vault_root, cfg, query=question, top_k=top_k, scope=scope, mode="hybrid")
    context_blocks: list[str] = []
    source_links: list[str] = []
    for i, h in enumerate(hits, start=1):
        context_blocks.append(
            f"[片段 {i}] 来源: [[{h['title']}]] ({h['rel_path']}) | 章节: {h['heading']}\n{h['excerpt']}"
        )
        link = f"[[{h['title']}]]"
        if link not in source_links:
            source_links.append(link)

    context_text = "\n\n---\n\n".join(context_blocks) if context_blocks else "（知识库中暂无直接匹配片段）"
    system_prompt = (
        "你是一个严谨的本地 Obsidian 个人知识库助手。请优先基于提供的知识库片段回答问题，"
        "用 Obsidian 双向链接 [[页面标题]] 标明依据来源；如果知识库内容不足，请明确区分哪些来自知识库、哪些是你的补充推理。"
    )
    user_prompt = f"### 问题\n{question}\n\n### 检索到的知识库上下文\n{context_text}"

    client = LLMClient(cfg)
    answer = client.chat(system_prompt, user_prompt)
    print(answer)

    if save:
        today = dt.date.today().isoformat()
        slug = re.sub(r'[\\/:*?"<>|\s]+', "-", question).strip("-")[:48] or "qa-note"
        qa_path = vault_root / cfg["vault"]["wiki_dir"] / "qa" / f"{today}-{slug}.md"
        qa_path.parent.mkdir(parents=True, exist_ok=True)
        sources_yaml = "\n".join(f'  - "{s}"' for s in source_links)
        content = (
            f"---\n"
            f'title: "{question}"\n'
            f"type: qa\n"
            f"tags:\n"
            f"  - qa\n"
            f"sources:\n"
            f"{sources_yaml or '  - \"[]\"'}\n"
            f"updated: {today}\n"
            f"---\n\n"
            f"# {question}\n\n"
            f"{answer}\n"
        )
        qa_path.write_text(content, encoding="utf-8")
        print(f"\n[SAVED] 问答已沉淀到: {qa_path.relative_to(vault_root).as_posix()}")


def cmd_doctor(vault_root: Path, cfg: dict[str, Any]) -> None:
    print("## 环境与配置诊断 (Doctor)\n")
    print(f"- Python: {sys.version.split()[0]}")
    print(f"- SQLite: {sqlite3.sqlite_version} (FTS5 可用)")
    print(f"- Vault: `{vault_root}`")
    print(f"- Embedding Provider: `{cfg['embedding']['provider']}` (fallback_to_local={cfg['embedding'].get('fallback_to_local')})")
    print(f"- LLM Provider: `{cfg['llm']['provider']}`")

    env_file = vault_root / ".llm-wiki" / ".env"
    print(f"- .env 文件: {'已存在' if env_file.exists() else '未创建（如需云端 API，请复制 .env.example 为 .env）'}")
    for key in ("OPENAI_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY"):
        present = bool(os.environ.get(key))
        print(f"  - {key}: {'已配置' if present else '未设置'}")

    # Quick Ollama probe if configured
    if cfg["embedding"]["provider"] == "ollama" or cfg["llm"]["provider"] == "ollama":
        base = cfg["llm"]["ollama"]["base_url"].rstrip("/")
        try:
            with urllib.request.urlopen(f"{base}/api/tags", timeout=3) as resp:
                tags = json.loads(resp.read().decode("utf-8"))
                models = [m["name"] for m in tags.get("models", [])]
                print(f"- Ollama ({base}): 在线，已安装模型: {', '.join(models) or '无'}")
        except Exception as e:
            print(f"- Ollama ({base}): 未检测到运行中的服务 ({e})")


def cmd_capture(
    vault_root: Path,
    cfg: dict[str, Any],
    title: str,
    project: str,
    machine: str,
    tags_csv: str,
    source_files_csv: str,
    content: str | None,
    content_file: Path | None,
    from_stdin: bool,
    subdir: str,
    no_index: bool,
    as_json: bool,
) -> None:
    if content_file is not None:
        body = content_file.read_text(encoding="utf-8-sig").strip()
    elif from_stdin:
        body = sys.stdin.read().lstrip("\ufeff").strip()
    elif content is not None:
        body = content.lstrip("\ufeff").strip()
    else:
        raise ValueError("必须提供 --content、--content-file 或 --stdin 之一。")

    if not body:
        raise ValueError("归档内容不能为空。")

    now = dt.datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    ts_prefix = now.strftime("%Y-%m-%d-%H%M")
    host = re.sub(r"[^A-Za-z0-9_\-]+", "-", (machine or socket.gethostname())).strip("-") or "host"
    slug = re.sub(r'[\\/:*?"<>|\s]+', "-", title).strip("-")[:48] or "capture"

    raw_dir = cfg["vault"].get("raw_dir", "raw").strip("/")
    sub_clean = subdir.strip("/\\") or "antigravity"
    target_dir = vault_root / raw_dir / sub_clean
    target_dir.mkdir(parents=True, exist_ok=True)

    candidate = target_dir / f"{ts_prefix}-{host}-{slug}.md"
    suffix = 2
    while candidate.exists():
        candidate = target_dir / f"{ts_prefix}-{host}-{slug}-{suffix}.md"
        suffix += 1

    tags = [t.strip() for t in tags_csv.split(",") if t.strip()] if tags_csv else []
    if "antigravity" not in tags:
        tags.insert(0, "antigravity")

    source_files = [s.strip() for s in source_files_csv.split(",") if s.strip()] if source_files_csv else []
    safe_title = title.replace('"', '\\"')
    safe_project = (project or "unknown").replace('"', '\\"')

    fm_lines = [
        "---",
        f'title: "{safe_title}"',
        "type: raw",
        "source_type: antigravity-capture",
        f'source_machine: "{host}"',
        f'source_project: "{safe_project}"',
    ]
    if source_files:
        fm_lines.append("source_files:")
        for sf in source_files:
            fm_lines.append(f'  - "{sf.replace(chr(34), chr(92) + chr(34))}"')
    else:
        fm_lines.append("source_files: []")
    fm_lines.append(f"captured: {date_str}")
    fm_lines.append("tags:")
    for t in tags:
        fm_lines.append(f"  - {t}")
    fm_lines.append("---")

    # Avoid duplicating top-level H1 if body already starts with one
    if body.lstrip().startswith("# "):
        doc_text = "\n".join(fm_lines) + "\n\n" + body + "\n"
    else:
        doc_text = "\n".join(fm_lines) + f"\n\n# {title}\n\n{body}\n"

    candidate.write_text(doc_text, encoding="utf-8")
    rel_path = candidate.relative_to(vault_root).as_posix()

    if not no_index:
        cmd_index(vault_root, cfg, full=False)

    if as_json:
        print(
            json.dumps(
                {
                    "status": "ok",
                    "rel_path": rel_path,
                    "abs_path": str(candidate),
                    "wikilink": f"[[{rel_path[:-3]}]]",
                    "machine": host,
                    "project": project or "unknown",
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"[CAPTURED] 已归档至: {rel_path}")
        print(f"[WIKILINK] [[{rel_path[:-3]}]]")


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Local LLM Wiki + Obsidian Hybrid Engine")
    p.add_argument("--vault", type=Path, default=Path.cwd(), help="Obsidian Vault 根目录")
    sub = p.add_subparsers(dest="command", required=True)

    p_idx = sub.add_parser("index", help="增量或全量构建混合检索索引")
    p_idx.add_argument("--full", action="store_true", help="强制全量重建索引")

    p_search = sub.add_parser("search", help="混合检索（FTS5 BM25 + 向量 RRF）")
    p_search.add_argument("query", type=str, help="查询关键词或自然语言问题")
    p_search.add_argument("--top-k", type=int, default=8, help="返回条数")
    p_search.add_argument("--scope", choices=["all", "wiki", "raw"], default="all", help="检索范围")
    p_search.add_argument("--mode", choices=["hybrid", "fts", "vector"], default="hybrid", help="检索模式")
    p_search.add_argument("--json", action="store_true", help="以 JSON 格式输出")

    p_lint = sub.add_parser("lint", help="知识库健康巡检")
    p_lint.add_argument("--json", action="store_true", help="以 JSON 格式输出")

    sub.add_parser("stats", help="查看知识库与索引统计")

    p_ask = sub.add_parser("ask", help="使用配置好的 LLM 后端直接基于知识库问答")
    p_ask.add_argument("question", type=str, help="问题内容")
    p_ask.add_argument("--top-k", type=int, default=6, help="召回片段数")
    p_ask.add_argument("--scope", choices=["all", "wiki", "raw"], default="all", help="检索范围")
    p_ask.add_argument("--save", action="store_true", help="将回答保存至 wiki/qa/")

    p_cap = sub.add_parser("capture", help="从其他项目或远端设备归档知识到 raw/antigravity/")
    p_cap.add_argument("--title", required=True, help="归档笔记标题")
    p_cap.add_argument("--project", default="", help="来源项目或工作区名称")
    p_cap.add_argument("--machine", default="", help="来源机器名（默认自动读取主机名）")
    p_cap.add_argument("--tags", default="", help="逗号分隔的标签列表")
    p_cap.add_argument("--source-files", default="", help="逗号分隔的来源文件路径")
    p_cap.add_argument("--content", default=None, help="直接传入的 Markdown 正文内容")
    p_cap.add_argument("--content-file", type=Path, default=None, help="从文件读取 Markdown 正文")
    p_cap.add_argument("--stdin", action="store_true", help="从标准输入读取 Markdown 正文")
    p_cap.add_argument("--subdir", default="antigravity", help="raw/ 下的目标子目录（默认 antigravity）")
    p_cap.add_argument("--no-index", action="store_true", help="归档后跳过增量索引")
    p_cap.add_argument("--json", action="store_true", help="以 JSON 格式输出")

    sub.add_parser("doctor", help="检查本地运行环境与模型后端连通性")
    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    vault_root = args.vault.resolve()
    load_dotenv(vault_root / ".llm-wiki" / ".env")
    cfg = load_config(vault_root)

    if args.command == "index":
        cmd_index(vault_root, cfg, full=args.full)
    elif args.command == "search":
        cmd_search(vault_root, cfg, args.query, args.top_k, args.scope, args.mode, args.json)
    elif args.command == "lint":
        cmd_lint(vault_root, cfg, args.json)
    elif args.command == "stats":
        cmd_stats(vault_root, cfg)
    elif args.command == "ask":
        cmd_ask(vault_root, cfg, args.question, args.top_k, args.scope, args.save)
    elif args.command == "capture":
        cmd_capture(
            vault_root=vault_root,
            cfg=cfg,
            title=args.title,
            project=args.project,
            machine=args.machine,
            tags_csv=args.tags,
            source_files_csv=args.source_files,
            content=args.content,
            content_file=args.content_file,
            from_stdin=args.stdin,
            subdir=args.subdir,
            no_index=args.no_index,
            as_json=args.json,
        )
    elif args.command == "doctor":
        cmd_doctor(vault_root, cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
