#!/bin/bash
# Full-load heat test for the children's Mac mini: 4 busy threads for SECONDS (default 120), sampled every 10 s.
# Prints package temperature, fan speed, CPU clock and package power. Low priority, so the desktop stays usable.
SECONDS_TOTAL=${1:-120}
RAPL=/sys/class/powercap/intel-rapl:0/energy_uj
pids=()
for _ in 1 2 3 4; do nice -n 19 python3 -c "while True: pass" & pids+=($!); done
trap 'kill "${pids[@]}" 2>/dev/null' EXIT
printf "%5s %6s %6s %6s %6s\n" secs pkgC fanRPM MHz watts
for ((t = 10; t <= SECONDS_TOTAL; t += 10)); do
  e1=$(cat $RAPL); sleep 10; e2=$(cat $RAPL)
  temp=$(sensors | awk '/Package id 0/{gsub(/[+°C]/,"",$4); print $4}')
  fan=$(sensors | awk '/Exhaust/{print $3}')
  mhz=$(awk '/cpu MHz/{s+=$4; n++} END{printf "%d", s/n}' /proc/cpuinfo)
  watts=$(( (e2 - e1) / 10000000 ))
  printf "%5s %6s %6s %6s %6s\n" "$t" "$temp" "$fan" "$mhz" "$watts"
done
