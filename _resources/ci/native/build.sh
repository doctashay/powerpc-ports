#!/bin/bash
set -euo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export LC_ALL=C
umask 022
tree=$1
prefix=$2
version=$3
architecture=$4
results=$5
mkdir -p "$results/logs"
[[ $(id -u) == 0 ]] || { echo 'Native worker requires noninteractive sudo'; exit 2; }
[[ $prefix == /opt/ppcports-ci-* && $prefix != *..* ]] || exit 2
[[ $(cd "$prefix" && pwd -P) == "$prefix" ]] || exit 2
test -f "$prefix/etc/macports/ci-builder"
actual_version=$(sw_vers -productVersion)
[[ $actual_version == "$version".* ]] || { echo "Expected $version, found $actual_version"; exit 2; }
processor=$(uname -p)
case "$architecture:$processor" in
    powerpc:powerpc|powerpc:ppc|intel:i386|intel:x86_64) ;;
    *) echo "Expected $architecture, found $processor"; exit 2 ;;
esac
port="$prefix/bin/port"
indexer="$prefix/bin/portindex"
test -x "$port" && test -x "$indexer"
tcl=$(head -n 1 "$port")
tcl=${tcl#\#!}
test -x "$tcl"
"$tcl" "$tree/_resources/ci/native/preflight.tcl" "$prefix" > "$results/engine.txt"
sw_vers > "$results/system.txt"
uname -a >> "$results/system.txt"
"$port" version >> "$results/system.txt"
"$port" -q installed > "$results/baseline-installed.txt"
lock="$prefix/var/macports/ci-build.lock"
mkdir "$lock" || { echo 'Another sweep owns this build prefix'; exit 2; }
sources="$prefix/etc/macports/sources.conf"
cp "$sources" "$lock/sources.conf"
restore() {
    cp "$lock/sources.conf" "$sources"
    rm -f "$lock/sources.conf"
    rmdir "$lock"
}
trap restore EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
{ printf 'file://%s\n' "$tree"; cat "$lock/sources.conf"; } > "$sources"
index_status=0
"$indexer" -f -e "$tree" > "$results/portindex.log" 2>&1 || index_status=$?
printf '%s\n' "$index_status" > "$results/index-status.txt"
test -f "$tree/PortIndex"
"$tcl" "$tree/_resources/ci/native/index-ports.tcl" "$tree/PortIndex" \
    "$tree/ci-port-directories.txt" "$results/indexed-ports.tsv" "$results/missing-portfiles.txt"
printf 'port\tportfile\tstatus\texit_code\n' > "$results/builds.tsv"
failed=0
count=0
while IFS=$'\t' read -r name directory; do
    count=$((count + 1))
    echo "[$version $architecture] $name ($directory)"
    status=0
    "$port" -N clean --work "$name" > "$results/logs/$name.log" 2>&1 || status=$?
    if [[ $status == 0 ]]; then
        "$port" -N -s -v destroot "$name" >> "$results/logs/$name.log" 2>&1 || status=$?
    fi
    if [[ $status == 0 ]]; then
        printf '%s\t%s\tpassed\t0\n' "$name" "$directory" >> "$results/builds.tsv"
    else
        printf '%s\t%s\tfailed\t%s\n' "$name" "$directory" "$status" >> "$results/builds.tsv"
        failed=$((failed + 1))
    fi
    "$port" -N clean --work "$name" >> "$results/logs/$name.log" 2>&1 || failed=$((failed + 1))
done < "$results/indexed-ports.tsv"
printf 'indexed_ports=%s\nfailed_builds=%s\nindex_status=%s\n' \
    "$count" "$failed" "$index_status" > "$results/summary.txt"
[[ $count != 0 && $failed == 0 && $index_status == 0 && ! -s "$results/missing-portfiles.txt" ]]
