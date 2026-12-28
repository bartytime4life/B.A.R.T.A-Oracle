#!/bin/sh
# All operations target the same ledger as the existing Linux launcher.
set -eu
umask 077
cd "$(dirname "$0")"
self="$PWD/Station.sh"
py=/usr/bin/python3
station() { "$py" -E -s -B field55.py "$@"; }
fail() { printf '%s\n' "$1" >&2; exit 1; }
[ "$(id -u)" != 0 ] || fail 'Use the regular Linux desktop user.'
case "${1:-menu}" in
  menu)
    command -v zenity >/dev/null || fail 'Run Station.sh help for terminal controls.'
    choice=$(zenity --list --title='Oracle · Public weather' --height=530 --width=470 \
        --column=Action --column='Central Park · Research only' --hide-column=1 --print-column=1 \
        check-update 'Check merged main' next 'Show next forecast and cooldowns' weather 'Check weather once and lock eligible paper forecasts' \
        health 'Check storage and launcher' verify 'Verify the public journal' backup 'Back up and check the public journal' \
        recovery 'Check the latest backup against the journal' timer-on 'Enable weather timer for this session…' \
        timer-restart 'Restart active weather timer…' timer-off 'Stop weather timer' \
        desktop-status 'Check desktop server' desktop-stop 'Stop desktop server' open 'Open paper research dashboard') || exit 0
    case "$choice" in
      open) exec /bin/sh "$self" open ;;
      timer-on|timer-restart)
        zenity --question --text='Approve public NWS checks twice an hour for this user session, including overnight? Eligible forecasts will be permanent.' || exit 0
        set -- "$choice" --confirm-recurring ;;
      check-update|next|weather|health|verify|backup|recovery|timer-off|desktop-status|desktop-stop) set -- "$choice" ;;
      *) exit 0 ;;
    esac
    if msg=$(/bin/sh "$self" "$@" 2>&1);then
      zenity --info --no-markup --width=560 --text="$msg"
    else
      zenity --error --text='Could not verify the selected action. Check station status in a terminal.'
    fi ;;
  next|status) station next ;;
  json) station next --json ;;
  weather) station collect --weather-only ;;
  check-update) "$py" -I -B scripts/station_update.py ;;
  update) [ "$#" = 2 ] || fail 'Supply the full reviewed main revision.'; "$py" -I -B scripts/station_update.py "$2" ;;
  health) "$py" -I -B scripts/desktop_check.py ;;
  verify) station verify ;;
  backup) station backup-check ;;
  recovery) station verify-backup ;;
  timer-on|timer-restart)
    [ "${2:-}" = --confirm-recurring ] || fail 'Review the recurring schedule and confirm explicitly.'
    if [ "$1" = timer-on ];then station enable --confirm-recurring;else station restart --confirm-recurring;fi ;;
  timer-off) station disable ;;
  desktop-status) exec /bin/sh Start-Kalshi.sh --status ;;
  desktop-stop) exec /bin/sh Start-Kalshi.sh --stop ;;
  open) exec "$py" -E -s -B oracle.py ;;
  *) echo 'Choose menu, check-update, update, next, json, weather, verify, backup, recovery, health, open, desktop-status, desktop-stop, timer-on, timer-restart or timer-off.' ;;
esac
