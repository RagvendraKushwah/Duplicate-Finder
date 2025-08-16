#!/usr/bin/env python3
import os, sqlite3, hashlib, argparse

DB_FILE = "files.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS files (
                    id INTEGER PRIMARY KEY,
                    path TEXT UNIQUE,
                    name TEXT,
                    size INTEGER,
                    mtime REAL,
                    sha256 TEXT
                )""")
    conn.commit()
    return conn

def sha256sum(filename):
    h = hashlib.sha256()
    try:
        with open(filename, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
    except (PermissionError, FileNotFoundError):
        return None
    return h.hexdigest()

def scan_folder(conn, folder):
    c = conn.cursor()
    for root, dirs, files in os.walk(folder):
        for fname in files:
            fpath = os.path.join(root, fname)
            try:
                stat = os.stat(fpath)
                file_hash = sha256sum(fpath)
                if file_hash:
                    c.execute("""INSERT OR REPLACE INTO files (path, name, size, mtime, sha256)
                                 VALUES (?, ?, ?, ?, ?)""",
                              (fpath, fname, stat.st_size, stat.st_mtime, file_hash))
            except Exception as e:
                print(f"Error on {fpath}: {e}")
    conn.commit()

def list_duplicates(conn):
    c = conn.cursor()
    c.execute("""SELECT sha256, COUNT(*) as cnt, GROUP_CONCAT(path, '\n') 
                 FROM files GROUP BY sha256 HAVING cnt > 1""")
    for sha, cnt, paths in c.fetchall():
        print(f"Duplicate ({cnt} copies) — SHA256: {sha}\n{paths}\n")

def search_files(conn, term):
    c = conn.cursor()
    c.execute("SELECT path FROM files WHERE name LIKE ?", (f"%{term}%",))
    for row in c.fetchall():
        print(row[0])

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Local File Indexer & Duplicate Finder")
    subparsers = parser.add_subparsers(dest="command")

    scan_parser = subparsers.add_parser("scan")
    scan_parser.add_argument("folder", help="Folder to scan")

    subparsers.add_parser("list-duplicates")

    search_parser = subparsers.add_parser("search")
    search_parser.add_argument("term", help="Search term in filename")

    args = parser.parse_args()
    conn = init_db()

    if args.command == "scan":
        scan_folder(conn, args.folder)
    elif args.command == "list-duplicates":
        list_duplicates(conn)
    elif args.command == "search":
        search_files(conn, args.term)
    else:
        parser.print_help()
