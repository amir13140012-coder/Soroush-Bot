#!/data/data/com.termux/files/usr/bin/bash
set -e

cd "$(dirname "$0")"

echo "در حال آماده‌سازی سخنگو..."

pkg install python -y
python -m pip install -r requirements.txt

mkdir -p plugins

echo
echo "نصب سخنگو کامل شد."
echo "برای شروع، دستور زیر را اجرا کن:"
echo "bash start.sh"
