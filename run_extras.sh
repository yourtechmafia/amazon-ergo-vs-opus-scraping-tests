#!/bin/zsh
# Extra runs (brief): Opus medium T4 x3; Ergo effort T4 x 3 tiers x 2; T3 ablation 2 runs x 2 toolsets x 2 models.
set -e
cd "$(dirname $0)"
D() { docker run --rm --env-file "${ENV_FILE:?set ENV_FILE to a file with SCRAPINGBEE_API_KEY and OPENROUTER_API_KEY}" -v "$PWD/results:/bench/results" ergo-opus-bench "$@"; }
D --model opus --task T4 --effort medium --runs 3 --label opus-medium
for e in low medium max; do D --model ergo --task T4 --effort $e --runs 2 --label ergo-effort; done
for r in 1 2; do for m in ergo opus; do
  D --model $m --task T3 --toolset raw --start $r --runs 1 --label ablation
  D --model $m --task T3 --toolset scrapingbee --start $r --runs 1 --label ablation
done; done
echo EXTRAS_DONE
