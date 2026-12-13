# ADR: Reward Point Scale (Uncalibrated — action required)

**Status:** Open (blocked on real-data calibration)  
**Date:** 2026-12-13

## Problem

Point scale is inconsistent between backend and frontend:

| Location | Rule | Effective scale |
|---|---|---|
| `packages/core/application/income_service.py` | `amount / 100000 * POINTS_PER_100K_IDR` (`POINTS_PER_100K_IDR=1`) | **1 point per Rp100,000** income |
| `packages/web/src/rewards/rewardEngine.js` | `SAVE_PER_100K: 1000`, `Math.floor(amount/100_000)*SAVE_PER_100K` | **1000 points per Rp100,000** savings |

Mismatch: **1000×**. Backend awards points on *income* (per 100k); frontend engine computes points on *savings* (per 100k) at 1000× scale and also awards daily-action points (100/50/etc). The two systems are not the same source of truth.

## Impact

- User-visible point totals / reward unlocks can drift depending on which path awards points.
- Any recalibration without backfill will make historical balances inconsistent.

## Decision needed (owner)

Pick one source of truth and one scale:

- **Option 1 (keep backend scale):** 1 pt / Rp100k. Lower frontend `SAVE_PER_100K` to 1 (and rebalance daily-action points). Minimal economy.
- **Option 2 (keep frontend scale):** 1000 pts / Rp100k. Raise backend `POINTS_PER_100K_IDR` to 1000. Matches current UI feel.
- **Option 3 (new scale):** define explicit economy table (income, savings, daily actions) with target "earn X points per week" and reward costs aligned.

Owner must provide: typical monthly income/expense/savings range + what "reasonable" weekly points should be. No sensitive raw dump required.

## Safe migration plan (when decided)

1. Freeze: record current `user_stats.reward_points` per profile (backup).
2. Decide scale + update constants in one config/shared location (backend + both frontends).
3. Write idempotent backfill script: `--dry-run` prints before/after per profile; `--apply` writes.
4. Run dry-run on staging copy; verify totals; run apply with backup.
5. Add invariant test: "Rp100k income/saving => N points" (single constant).
6. Verify UI and backend show same balance.

## Do not

- Do not guess the scale.
- Do not change production scale without backup + dry-run + backfill.
- Do not apply different scales in frontend and backend.
