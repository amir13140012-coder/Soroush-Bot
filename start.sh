#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$(dirname "$0")"

REPO_URL="https://github.com/amir13140012-coder/Soroush-Bot/raw/refs/heads/main/soroush_bot_friends.zip"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

echo "در حال بررسی نسخه جدید سخنگو..."
if curl -fL --connect-timeout 15 "$REPO_URL" -o "$TMP_DIR/update.zip" &&
   unzip -tq "$TMP_DIR/update.zip" >/dev/null &&
   unzip -oq "$TMP_DIR/update.zip" -d "$TMP_DIR/release"; then
    for file in sokhango.py plugin_manager.py requirements.txt install.sh start.sh README_FA.txt; do
        if [ -f "$TMP_DIR/release/$file" ]; then
            cp -f "$TMP_DIR/release/$file" "./$file"
        fi
    done
    if [ -d "$TMP_DIR/release/plugins/catalog" ]; then
        mkdir -p plugins/catalog
        cp -f "$TMP_DIR/release/plugins/catalog/"*.py plugins/catalog/ 2>/dev/null || true
    fi
    echo "بررسی و دریافت نسخه جدید انجام شد."
    python -m pip install -r requirements.txt
else
    echo "دریافت نسخه جدید ممکن نشد؛ نسخه فعلی اجرا می‌شود."
fi

python sokhango.py
