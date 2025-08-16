# 🗂️ Duplicate Finder (POC)

A lightweight Flask-based tool to **scan multiple folders**, **find duplicate files**, and help manage disk space.  
Built for Mac but works cross-platform (Linux/Windows).

---

## 🚀 Features (current)
- Scan single or multiple folders for duplicate files
- Show file hashes and duplicate groups
- Simple Flask UI to browse results

## 🛠 Planned Features (Roadmap)
- Exclusion filters (`.git/`, `node_modules/`, system folders)
- File size + modification date display
- Pagination for large duplicate sets
- Cancel scan + progress bar
- CSV export of duplicate results
- Dockerized deployment
- Tests with Pytest

---

## 📦 Installation
Clone the repo:
```bash
git clone https://github.com/<your-username>/duplicate-finder.git
cd duplicate-finder
