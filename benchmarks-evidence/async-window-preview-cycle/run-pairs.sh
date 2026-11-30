#!/usr/bin/env bash
set -euo pipefail

mode=${1:?pilot, control, or comparison}
baseline=$(realpath "${2:?baseline checkout with probe}")
candidate=$(realpath "${3:?candidate checkout with probe}")
output=$(realpath -m "${4:?output directory}")
image=${5:?Sway 1.12 lab image}
uid=${SUDO_UID:-$(id -u)}
gid=${SUDO_GID:-$(id -g)}

run() {
    local tree=$1 path=$2 count=$3 trials=$4
    install -d -o "$uid" -g "$gid" "$path"
    printf '%s\n' "$path"
    docker run --rm --network none --user "$uid:$gid" -e HOME=/tmp \
        -e "LAB_PREVIEW_WINDOWS=$count" -e "LAB_PREVIEW_TRIALS=$trials" \
        -v "$tree:/src:ro" -v "$path:/evidence" "$image" \
        dbus-run-session -- bash /src/tests/visual/shared/linux/native_services.sh \
        --session sway preview-latency > "$path/run.log" 2>&1
    test -s "$path/async-preview.json"
}

if [ "$mode" = pilot ]; then
    run "$baseline" "$output/1" 1 1
    run "$baseline" "$output/4" 4 1
    exit
fi

for pair in 1 2 3 4; do
    case $mode in
        control) first=$baseline; second=$baseline ;;
        comparison)
            if (( pair % 2 )); then
                first=$baseline; second=$candidate
            else
                first=$candidate; second=$baseline
            fi
            ;;
        *) exit 2 ;;
    esac
    for count in 1 4; do
        run "$first" "$output/pair-$pair/a/$count" "$count" 3
        run "$second" "$output/pair-$pair/b/$count" "$count" 3
    done
done
