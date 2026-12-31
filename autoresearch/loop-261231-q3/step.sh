#!/bin/sh
# 用法：step.sh <輪次> "<改了什麼>"　（model.py 已改好、尚未 commit）
export PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1
PY=${PYTHON:-python}
D=autoresearch/loop-261231-q3
git add model.py
git commit -q -m "experiment: $2" || { echo "no-op"; exit 1; }
SHA=$(git rev-parse --short HEAD); BEST=$(cat $D/best)
if git diff --quiet "$(cat $D/eval_base)" HEAD -- evaluate.py split; then G=pass; else G=fail; fi
if OUT=$($PY evaluate.py); then M=$(echo "$OUT" | tail -1); else M=nan; fi
echo "$OUT" | head -1
DELTA=$($PY -c "print(f'{float(\"$M\")-float(\"$BEST\"):+.6f}')")
if [ $G = pass ] && $PY -c "import sys; sys.exit(0 if float('$M')>float('$BEST') else 1)"; then
  S=keep; echo $M > $D/best
else
  S=discard; [ $M = nan ] && S=crash; git revert --no-edit HEAD >/dev/null
fi
printf '%s\t%s\t%s\t%s\t%s\t%s\t-\t%s\t%s\n' "$1" "$(date +%FT%T)" $SHA $M $DELTA $G $S "$2" >> $D/results.tsv
echo "iter $1 | $2 | CV=$M delta=$DELTA guard=$G -> $S"
