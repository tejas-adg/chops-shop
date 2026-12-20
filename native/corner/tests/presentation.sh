#!/usr/bin/env bash
# Exercise the packaged launcher on disposable sockets, without a desktop or pixel capture.
set -euo pipefail
umask 077
app_dir=$1
here=$(cd "$(dirname "$0")" && pwd)
for tool in labwc wlr-randr; do
    command -v "$tool" >/dev/null || { echo "Missing $tool on PATH" >&2; exit 1; }
done
[[ -x "$app_dir/chops-shop-corner" ]]
root=$(mktemp -d /tmp/corner-check.XXXXXXXX)
parent=
preview=
cleanup() {
    local rc=$?
    trap - EXIT INT TERM
    for pid in "$preview" "$parent"; do
        if [[ -n $pid ]]; then
            kill -TERM "$pid" 2>/dev/null || true
            wait "$pid" 2>/dev/null || true
        fi
    done
    if ((rc != 0)); then
        echo "Preview check failed after ${count:-0} commands" >&2
        tail -n 12 "$root"/{parent,preview}.log >&2 2>/dev/null || true
    fi
    rm -rf -- "$root"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
mkdir -p "$root"/{home,config/labwc,cache,data,tmp,check}
printf '%s\n' '<labwc_config><core><xwaylandPersistence>no</xwaylandPersistence></core></labwc_config>' \
    > "$root/config/labwc/rc.xml"

# Check the environment at exec time, then run the actual compositor and client.
cat > "$root/check/labwc" <<'SH'
#!/usr/bin/env bash
set -eu
case "$WLR_BACKENDS" in
    wayland) test "${WLR_SCENE_DISABLE_DIRECT_SCANOUT:-}" = 1 ;;
    headless) test -z "${WLR_SCENE_DISABLE_DIRECT_SCANOUT+x}" ;;
    *) exit 1 ;;
esac
export PATH="${PATH#*:}"
exec labwc "$@"
SH
cat > "$root/check/chops-shop-corner" <<'SH'
#!/usr/bin/env bash
set -eu
test -z "${WLR_SCENE_DISABLE_DIRECT_SCANOUT+x}"
export PATH="${PATH#*:}"
exec chops-shop-corner "$@"
SH
chmod +x "$root/check"/{labwc,chops-shop-corner}
private=(env -i "PATH=$root/check:$app_dir:$PATH" "LD_LIBRARY_PATH=${LD_LIBRARY_PATH:-}" LANG=C.UTF-8
    "HOME=$root/home" "XDG_RUNTIME_DIR=$root" "XDG_CONFIG_HOME=$root/config"
    "XDG_DATA_HOME=$root/data" "XDG_CACHE_HOME=$root/cache" "TMPDIR=$root/tmp"
    "DBUS_SESSION_BUS_ADDRESS=unix:path=$root/no-session-bus"
    "DBUS_SYSTEM_BUS_ADDRESS=unix:path=$root/no-system-bus")

mkfifo "$root/input" "$root/replies"
exec 3<>"$root/input" 4<>"$root/replies"
start_preview() {
    "${private[@]}" "$@" --dev-control <&3 >&4 3>&- 4>&- 2>"$root/preview.log" &
    preview=$!
    IFS= read -r -t 40 reply <&4
    [[ $reply == "ready seq=1 "* && $reply == *' size=1920x1080 scale=1 world=sky1-classic-514929 '* ]]
    outputs=("$root"/shop-corner.????????/wayland-0)
    [[ ${#outputs[@]} == 1 && -S ${outputs[0]} ]]
}
stop_preview() {
    printf 'quit\n' >&3
    wait "$preview"
    preview=
    [[ ! -e ${outputs[0]} ]]
}

start_preview "$here/../preview-nested" --headless
stop_preview

"${private[@]}" WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_HEADLESS_OUTPUTS=1 \
    labwc -C "$root/config/labwc" >"$root/parent.log" 2>&1 3>&- 4>&- &
parent=$!
outer=("${private[@]}" "WAYLAND_DISPLAY=$root/wayland-0")
for ((i=0; i<200; i++)); do
    if [[ -S $root/wayland-0 ]] && "${outer[@]}" wlr-randr 2>/dev/null | grep -q '^HEADLESS-1 '; then
        break
    fi
    kill -0 "$parent"
    sleep .05
done
[[ -S $root/wayland-0 ]]
"${outer[@]}" wlr-randr --output HEADLESS-1 --custom-mode 1920x1080@60Hz --scale 1
start_preview "WAYLAND_DISPLAY=$root/wayland-0" WLR_RENDERER=pixman "$here/../preview-nested"
mode=$("${private[@]}" "XDG_RUNTIME_DIR=${outputs[0]%/*}" WAYLAND_DISPLAY=wayland-0 wlr-randr)
[[ $mode == "WL-1 "* && $mode == *'1920x1080 px (current)'* &&
   $mode == *'Scale: 1.000000'* && $mode == *'Transform: normal'* ]]

count=0
previous=0
reset=
check_case() {
    local label=$1 seed=$2 us op
    shift 2
    for us in 0 "$@"; do
        if ((us == 0)); then
            op=reset
            printf 'reset %s %s\n' "$label" "$seed" >&3
        else
            op=frame
            printf 'frame %s\n' "$us" >&3
        fi
        IFS= read -r -t 40 reply <&4
        [[ $reply == "$op seq=$((count + 2)) case=$label seed=$seed time_us=$us sky_us=$us "* ]]
        [[ $reply == *' size=1920x1080 scale=1 world=sky1-classic-514929 '* ]]
        [[ $reply =~ input_ns=([0-9]+)\ paint_ns=([0-9]+)\ presented_ns=([0-9]+)\  ]]
        (( previous <= BASH_REMATCH[1] && BASH_REMATCH[1] <= BASH_REMATCH[2] &&
           BASH_REMATCH[2] <= BASH_REMATCH[3] && BASH_REMATCH[3] > previous ))
        previous=${BASH_REMATCH[3]}
        [[ $reply =~ reset_id=([a-f0-9-]{36})$ ]]
        if [[ $op == reset ]]; then
            [[ ${BASH_REMATCH[1]} != "$reset" ]]
            reset=${BASH_REMATCH[1]}
        else
            [[ ${BASH_REMATCH[1]} == "$reset" ]]
        fi
        count=$((count + 1))
    done
}

# Reset at time zero, then step one elapsed microsecond value at a time.
check_case arrival 13 180001 1650000 2720000 3150000 3770000 4300000 10000000 22800000
check_case splash 42 3320000 6080000 6280000 6400000 11280000 20920000 24000000
check_case 42 42 12831249 13446849 13446851 13446851 15000000 28000000
check_case nap 42 10000000 155000000 310000000 316000000
check_case splash 42 6280000
check_case 42 42 13446851
[[ $count == 33 ]]
stop_preview
echo "Verified headless launch and $count nested presentation replies."
