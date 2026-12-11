#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"

# 一遍：断流守望本体（旧单点夹具）
iverilog -g2012 -I rtl -o "$OUT/break.vvp" rtl/break_watch.v tb/tb_uart_break.v
vvp "$OUT/break.vvp" | tee "$OUT/break.log"
grep -q "TB_PASS" "$OUT/break.log"

# 二遍：断流标记页长拉低四组样本 + 短低电平对照，两种口径成对核验
RTL="rtl/baud_gen.v rtl/parity_unit.v rtl/uart_tx.v rtl/uart_rx.v rtl/break_watch.v rtl/break_hook.v rtl/mid_pulse.v rtl/sticky_err.v rtl/dual_lane.v rtl/batch_lane.v rtl/uart_top.v"
iverilog -g2012 -I rtl -o "$OUT/break_samples.vvp" $RTL tb/tb_break_samples.v
vvp "$OUT/break_samples.vvp" | tee "$OUT/break_samples.log"
grep -q "TB_PASS" "$OUT/break_samples.log"
grep -q "BRK_FAIL" "$OUT/break_samples.log" && { echo "BREAK_FAIL samples_mismatch" | tee -a "$OUT/break.log"; exit 1; }

echo "BREAK_PASS" | tee -a "$OUT/break.log"
