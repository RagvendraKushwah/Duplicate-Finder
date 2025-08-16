import os, sqlite3, hashlib, threading, csv, datetime, sqlite3, math
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, Response
from flask_paginate import Pagination, get_page_parameter

DB_FILE = "files.db"

app = Flask(__name__)
app.secret_key = "dev"
# Pagination settings
ITEMS_PER_PAGE = 10

scan_status = {
    "in_progress": False,
    "total": 0,
    "processed": 0,
    "current_folder": "",
    "cancel_requested": False
}

def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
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

def count_files(folder):
    total = 0
    for _, _, files in os.walk(folder):
        total += len(files)
    return total

def scan_folder_bg(folder):
    global scan_status
    conn = get_db()
    c = conn.cursor()
    scan_status.update({
        "in_progress": True,
        "cancel_requested": False,
        "total": count_files(folder),
        "processed": 0,
        "current_folder": folder
    })

    for root, dirs, files in os.walk(folder):
        for fname in files:
            if scan_status["cancel_requested"]:
                print("Scan cancelled by user")
                conn.commit()
                conn.close()
                scan_status["in_progress"] = False
                return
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
            scan_status["processed"] += 1

    conn.commit()
    conn.close()
    scan_status["in_progress"] = False


def init_db():
    conn = get_db()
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
    conn.close()

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/scan", methods=["POST"])
def scan():
    folder = request.form.get("folder")
    if not folder or not os.path.exists(folder):
        flash("Folder does not exist")
        return redirect(url_for("index"))

    threading.Thread(target=scan_folder_bg, args=(folder,), daemon=True).start()
    return redirect(url_for("scan_progress_page"))

@app.route("/scan-progress")
def scan_progress_api():
    return jsonify(scan_status)

@app.route("/scan-progress-page")
def scan_progress_page():
    return render_template("scan_progress.html")

@app.template_filter('datetimeformat')
def datetimeformat(value):
    return datetime.datetime.fromtimestamp(value).strftime('%Y-%m-%d %H:%M:%S')

@app.route("/duplicates")
def duplicates():
    page = request.args.get("page", 1, type=int)
    offset = (page - 1) * ITEMS_PER_PAGE

    conn = get_db()

    c = conn.cursor()
    c.execute("""SELECT sha256, COUNT(*) as cnt
                 FROM files GROUP BY sha256 HAVING cnt > 1""")
    hashes = c.fetchall()
    start = (page - 1) * ITEMS_PER_PAGE
    end = start + ITEMS_PER_PAGE
    dup_list = []
    for row in hashes[start:end]:
        c.execute("SELECT path, size, mtime FROM files WHERE sha256=?", (row["sha256"],))
        dup_list.append({
            "sha256": row["sha256"],
            "files": [(r["path"], r["size"], r["mtime"]) for r in c.fetchall()]
        })
    conn.close()
    total = len(hashes)
    pagination = type("PaginationObj", (), {
        "items": dup_list,
        "has_prev": page > 1,
        "has_next": end < total,
        "prev_num": page - 1,
        "next_num": page + 1
    })()
    return render_template("duplicates.html", duplicates=pagination)

@app.route("/export-duplicates")
def export_duplicates():
    conn = get_db()
    c = conn.cursor()
    c.execute("""SELECT sha256, path, size, mtime
                 FROM files
                 WHERE sha256 IN (
                    SELECT sha256 FROM files GROUP BY sha256 HAVING COUNT(*) > 1
                 ) ORDER BY sha256""")
    rows = c.fetchall()
    conn.close()

    def generate():
        writer = csv.writer(Response(), lineterminator="\n")
        writer.writerow(["Hash", "Path", "Size (bytes)", "Last Modified"])
        for row in rows:
            writer.writerow([row["sha256"], row["path"], row["size"], datetimeformat(row["mtime"])])
        return writer

    output = []
    output.append(["Hash", "Path", "Size (bytes)", "Last Modified"])
    for row in rows:
        output.append([row["sha256"], row["path"], row["size"], datetimeformat(row["mtime"])])
    si = "\n".join([",".join(map(str, line)) for line in output])
    return Response(si, mimetype="text/csv",
                    headers={"Content-Disposition": "attachment;filename=duplicates.csv"})

@app.route("/search", methods=["POST"])
def search():
    term = request.form.get("term", "")
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT path FROM files WHERE name LIKE ?", (f"%{term}%",))
    results = c.fetchall()
    conn.close()
    return render_template("search.html", results=results, term=term)

@app.route("/cancel-scan", methods=["POST"])
def cancel_scan():
    global scan_status
    scan_status["cancel_requested"] = True
    return jsonify({"status": "cancelling"})

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
