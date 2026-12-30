#!/usr/bin/env bash
# A private, disposable review installation only.
set -eu
tool="$(dirname "$0")/release_desk.py"
root="${1:?Supply the directory reserved for isolated release slots}"
run() { "${ORACLE_PYTHON:-python3}" -E -s -B "$tool" "$@" --root "$root"; }
echo 'Oracle review • HOLD / ABSTAIN • launch uses a temporary ledger'
select action in launch check install verify diagnose backup audit restore rollback guide quit
do
  case "$action" in
    install)
      run diagnose
      read -rp 'Approved full commit SHA: ' revision
      read -rp 'Current sandbox SHA (blank on first install): ' old
      run stage --revision "$revision"
      args=()
      if [[ -n "$old" ]]; then args=(--current "$old"); fi
      run select --revision "$revision" "${args[@]}" ;;
    backup|audit|restore)
      read -rp 'Closed source directory: ' source
      args=(--source "$source")
      if [[ "$action" != backup ]]; then
        read -rp 'Independent manifest SHA-256: ' digest
        args+=(--digest "$digest")
      fi
      if [[ "$action" != audit ]]; then
        read -rp 'New destination: ' dest
        args+=(--destination "$dest")
      fi
      run "$action" "${args[@]}" ;;
    launch|check|verify|diagnose|rollback|guide) run "$action" ;;
    quit) exit 0 ;;
    *) echo 'Choose a number.'; continue ;;
  esac
  break
done
