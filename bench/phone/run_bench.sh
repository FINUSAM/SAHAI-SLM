#!/data/data/com.termux/files/usr/bin/bash
# Phone benchmark for the M2 candidate models. Run it in Termux, from the llama.cpp folder:
#     bash run_bench.sh ~/models
# It reads the token counts from sizes.env (made on the laptop by `make bench-sizes`) and
# writes one results file per model into ./sahai_bench/. Nothing is sent anywhere.
set -u
MODELS_DIR="${1:?give the folder that holds the .gguf files}"
HERE="$(cd "$(dirname "$0")" && pwd)"
source "$HERE/sizes.env"
THREADS="${THREADS:-4}"
BENCH="${BENCH:-./build/bin/llama-bench}"
REPS="${REPS:-3}"
EXTRA="${EXTRA:-}"  # more llama-bench options, for example EXTRA="--repack 0"
OUT="${OUT:-./sahai_bench}"
mkdir -p "$OUT"
[ -x "$BENCH" ] || { echo "llama-bench not found: build llama.cpp first (see README.md)"; exit 1; }
TIME="${TIME:-/data/data/com.termux/files/usr/bin/time}"  # GNU time; /usr/bin/time on a laptop
[ -x "$TIME" ] || { echo "run: pkg install time"; exit 1; }

{ if command -v getprop >/dev/null; then
    echo "device: $(getprop ro.product.manufacturer) $(getprop ro.product.model)"
    echo "android: $(getprop ro.build.version.release)  soc: $(getprop ro.soc.model)"
  else
    echo "device: $(uname -srm), not a phone"
  fi
  echo "ram: $(grep MemTotal /proc/meminfo)"
  echo "llama.cpp: $(git rev-parse --short HEAD 2>/dev/null)  threads: $THREADS"; } > "$OUT/device.txt"

for name in $MODELS; do
  file_var="FILE_${name//[-.]/_}"; file="$MODELS_DIR/${!file_var}"
  prefix_var="PREFIX_${name//[-.]/_}"; request_var="REQUEST_${name//[-.]/_}"
  output_var="OUTPUT_${name//[-.]/_}"
  prefix=${!prefix_var}; request=${!request_var}; output=${!output_var}
  full=$((prefix + request))
  [ -f "$file" ] || { echo "skip $name: $file not found"; continue; }
  log="$OUT/$name.txt"
  echo "== $name  prefix=$prefix request=$request output=$output" | tee "$log"
  # 1. load time: a run that reads the model and makes one token
  $TIME -f "load_and_one_token_seconds=%e peak_rss_kb=%M" \
    "$BENCH" -m "$file" -p 0 -n 1 -r 1 -t "$THREADS" $EXTRA -o md >> "$log" 2>> "$log"
  # 2. cold request: the whole prompt (instructions + examples + request), then the answer
  $TIME -f "cold_peak_rss_kb=%M" \
    "$BENCH" -m "$file" -p "$full" -n "$output" -r "$REPS" -t "$THREADS" $EXTRA -o md >> "$log" 2>> "$log"
  # 3. warm request: the fixed part is already in the cache (depth), only the request is read
  "$BENCH" -m "$file" -d "$prefix" -p "$request" -n "$output" -r "$REPS" -t "$THREADS" $EXTRA -o md \
    >> "$log" 2>> "$log"
  echo "done $name"
done
echo "Send back the files in $OUT"
