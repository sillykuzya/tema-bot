#!/usr/bin/env bash
# Запуск бота с автоперезапуском при падении и записью лога в bot.log.
set -u

cd "$(dirname "$0")" || exit 1

LOG_FILE="${BOT_LOG_FILE:-$PWD/bot.log}"
PID_FILE="${BOT_PID_FILE:-$HOME/.tema-bot.pid}"

if [ -f ".venv/bin/activate" ]; then
    # shellcheck disable=SC1091
    source .venv/bin/activate
fi

echo "$$" > "$PID_FILE"

cleanup() {
    rm -f "$PID_FILE"
    exit 0
}
trap cleanup INT TERM

while true; do
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Запуск бота" >> "$LOG_FILE"
    python bot.py >> "$LOG_FILE" 2>&1
    code=$?
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Бот завершился (код $code), перезапуск через 5 сек" >> "$LOG_FILE"
    sleep 5
done
