"""Disposable SQLite index. Markdown owns the records and their permissions."""

import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from notes import ID, inventory, linked, read, sections, state


def cache_path(kit):
    folder = kit / ".cache"
    folder.mkdir(mode=0o700, exist_ok=True)
    if linked(folder):
        raise OSError("Linked cache directory")
    path = folder / "search.sqlite3"
    for suffix in ("", "-journal", "-wal", "-shm"):
        item = folder / (path.name + suffix)
        if item.is_symlink() or (item.exists() and (linked(item) or item.stat().st_nlink != 1)):
            raise OSError("Linked cache file")
    ignore = folder / ".gitignore"
    if not ignore.exists():
        with ignore.open("x", encoding="utf-8") as stream:
            stream.write("/search.sqlite3*\n/.gitignore\n")
    return path


def create(db):
    db.execute("""CREATE TABLE files (
        path TEXT PRIMARY KEY, stamp TEXT, decision TEXT, status TEXT, keywords TEXT
    )""")
    db.execute("CREATE INDEX by_decision ON files(decision)")
    db.execute("""CREATE TABLE headings (
        path TEXT, depth INTEGER, title TEXT, line INTEGER, status TEXT,
        folded TEXT, body TEXT
    )""")
    db.execute("CREATE INDEX by_path ON headings(path)")
    try:
        db.execute("""CREATE VIRTUAL TABLE terms USING fts5(
            folded, body, keywords, tokenize='trigram case_sensitive 1'
        )""")
    except sqlite3.OperationalError as exc:
        if "tokenizer" not in str(exc) and "no such module" not in str(exc):
            raise
    db.execute("PRAGMA user_version=1")


def add(db, path, key, stamp, archive, indexed):
    source = read(path, archive)
    if source is None:
        return
    meta, text = source
    ident = ID.match(path.stem)
    status = meta.get("status", "")
    keywords = (meta.get("aliases", "") + " " + meta.get("summary", "")).casefold()
    db.execute("INSERT INTO files VALUES (?,?,?,?,?)",
               (key, stamp, ident[0].casefold() if ident else "", status, keywords))
    stack = {}
    for depth, title, line, body in sections(text):
        stack = {level: value for level, value in stack.items() if level < depth}
        explicit = state(title, body)
        if explicit:
            stack[depth] = explicit
        effective = stack[max(stack)] if stack else (status if depth == 1 else "")
        folded = title.casefold()
        body = body.casefold()
        row = db.execute("INSERT INTO headings VALUES (?,?,?,?,?,?,?)",
                         (key, depth, title, line, effective, folded, body))
        if indexed:
            db.execute("INSERT INTO terms(rowid, folded, body, keywords) VALUES (?,?,?,?)",
                       (row.lastrowid, folded, body,
                        path.stem.casefold() + " " + keywords if depth == 1 else ""))


def refresh(db, base, roots, archive, exact):
    # Serialize discovery and refresh so another process cannot publish an older snapshot.
    db.execute("BEGIN IMMEDIATE")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version == 0:
        create(db)
    elif version != 1:
        raise sqlite3.DatabaseError("Unknown index version")
    indexed = bool(db.execute("SELECT 1 FROM sqlite_master WHERE name='terms'").fetchone())
    # Decision IDs come from filenames. Check for new and duplicate names, but
    # only open matching records. A topic search refreshes the whole index.
    if exact:
        previous = dict(db.execute("SELECT path, stamp FROM files WHERE decision=?", (exact,)))
    else:
        previous = dict(db.execute("SELECT path, stamp FROM files"))
    changed = []
    prefix = str(base) + os.sep
    for folder in [base, *roots]:
        for filename, info in inventory(folder, archive, exact):
            if exact:
                ident = ID.match(Path(filename).stem)
                if not ident or ident[0].casefold() != exact:
                    continue
            if folder == base:
                key = filename.removeprefix(prefix).replace(os.sep, "/")
            else:
                key = os.path.relpath(filename, base).replace(os.sep, "/")
            stamp = f"{info.st_mtime_ns}:{info.st_ctime_ns}:{info.st_size}"
            if previous.get(key) == stamp:
                del previous[key]
            else:
                changed.append((Path(filename), key, stamp))
    for key in previous:
        if indexed:
            db.execute("DELETE FROM terms WHERE rowid IN (SELECT rowid FROM headings WHERE path=?)", (key,))
        db.execute("DELETE FROM headings WHERE path=?", (key,))
        db.execute("DELETE FROM files WHERE path=?", (key,))
    for path, key, stamp in changed:
        add(db, path, key, stamp, archive, indexed)
    return indexed


def candidates(db, indexed, exact, words):
    sql = """SELECT path, depth, title, line, h.status, folded, body, f.status, keywords, decision
             FROM files f JOIN headings h USING(path)"""
    if exact:
        return db.execute(sql + " WHERE decision=? ORDER BY line", (exact,))
    # Trigrams preserve partial identifiers. Short tokens need the full substring scorer.
    if indexed and all(len(word) >= 3 for word in words):
        pattern = " OR ".join('"' + word + '"' for word in words)
        sql += " WHERE h.rowid IN (SELECT rowid FROM terms WHERE terms MATCH ?) ORDER BY h.rowid"
        return db.execute(sql, (pattern,))
    return db.execute(sql + " ORDER BY h.rowid")


def lookup(base, roots, archive, exact, words, score):
    def query(location):
        with closing(sqlite3.connect(location)) as db, db:
            indexed = refresh(db, base, roots, archive, exact)
            return score(candidates(db, indexed, exact, words))

    if not archive:
        try:
            return query(cache_path(base.parent))
        except (sqlite3.Error, OSError) as exc:
            print(f"Search cache unavailable ({exc}). Using an in-memory index.", file=sys.stderr)
    return query(":memory:")
