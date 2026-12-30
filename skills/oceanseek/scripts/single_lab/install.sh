#!/usr/bin/env bash
# Only invoked in the newly created, private lab directory.
set -Eeuo pipefail
set +x
umask 077
exec </dev/null
mode=$1
export PATH=/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
base=/data/1/oceanseek
trap 'echo "FAILED at ${BASH_SOURCE[0]}:$LINENO. See ~/oceanseek-lab/install.log" >&2' ERR
exec 3>&1
exec >>install.log 2>&1
report() { echo "$*"; echo "$*" >&3; }
start_service() {
    local unit="oceanseek-$1.service"
    sudo -n install -m644 "$unit" /etc/systemd/system/
    sudo -n systemctl daemon-reload
    sudo -n systemctl enable --now "$unit"
}
import_images() {
    local archive ref expected actual n=0
    while read -r archive ref expected; do
        report "Import $ref"
        if [[ $mode == compose ]]; then
            "${DOCKER[@]}" load -i "$archive"
            actual=$("${DOCKER[@]}" image inspect --format '{{.Id}}' "$ref")
        else
            sudo -n /usr/local/bin/k3s ctr -n k8s.io images import --platform linux/amd64 "$archive"
            actual=$("${CRI[@]}" inspecti "$ref" | jq -er '.status.id')
        fi
        [[ "$actual" == "$expected" ]]
        printf '%s %s\n' "$ref" "$actual" >>images.verified
        n=$((n+1))
    done <images.list
    [[ $n == "$1" ]]
    report "$n images verified"
}
report "Starting $mode on $(hostname)"
source "./$mode.sh"
source ./sql.sh >sql-result.txt
grep -Fxq 'SQL PASS' sql-result.txt
cat sql-result.txt >&3
if [[ -n ${PF_PID:-} ]]; then
    kill "$PF_PID"
    wait "$PF_PID" || true
    trap - EXIT
fi
report "PASS unattended $mode"
