#!/bin/zsh
# Core matrix: 3 runs x 6 tasks x 2 models, interleaved (run-major, models alternate).
# Each run in a fresh throwaway container; results/ mounted from the host.
set -e
cd "$(dirname $0)"
for r in 1 2 3; do
  for t in T1 T2 T3 T4 T5 T6; do
    for m in ergo opus; do
      docker run --rm --env-file "${ENV_FILE:?set ENV_FILE to a file with SCRAPINGBEE_API_KEY and OPENROUTER_API_KEY}" -v "$PWD/results:/bench/results" ergo-opus-bench --model $m --task $t --start $r --runs 1 --label core
    done
  done
done
echo CORE_DONE
