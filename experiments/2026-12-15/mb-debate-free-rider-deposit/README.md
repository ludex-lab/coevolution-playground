# mb-debate-free-rider-deposit

Paper: [arXiv 2612.18151](https://arxiv.org/abs/2612.18151) — *When Debaters Are Self-Interested: Free-Riders Emerge in Multi-Agent Debate*.

## What this toy does

Pure-Python (stdlib only) sketch of **N = 4** debaters choosing **H** (honest effort, cost `c`, contributes to shared accuracy) or **F** (free-ride). Baseline payoffs follow a public-goods form `u_i = r·b·H_count/N − c·𝟙[i is H]`. A **deposit-refund** layer posts deposit `d`; refunds are returned only if a stylized check clears it (honest: probability `p_h`; free-rider false-clear: `q`). **Forfeited deposits are burned** (not redistributed to others). The script exhaustively lists pure Nash equilibria, runs best-response and discrete replicator dynamics, Monte Carlo refund noise, and a deposit sweep.

## What it does **not** claim

- Not a reproduction of the paper’s full model, experiments, or numeric results.
- Check probabilities `p_h` / `q` are assumed, not estimated from data.
- Burned forfeitures (no redistribution) simplify the story.
- **Different refund rule from the paper.** The refund rule here is *INDIVIDUAL*: a per-agent check (honest clears with p_h, free rider false-clears with q), so d* = (c − r·b/N)/(p_h − q) ≈ 0.588 is this toy's threshold only. The paper's deposit-refund (Def. 2 / Cor. 1) is *COLLECTIVE*: R(h) = D·Q(h)/Q̄, without identifying free riders, with threshold D_min = Q̄(δ/ΔQ(n) − 1/n). Under the paper's rule with these same parameters, D_min = 2 (not 0.588), so at d = 1.0 the paper's rule still gives FFFF (all-free-ride remains the unique pure NE).
- **Q is linear here; the paper assumes strictly concave Q** (Assumption 1). Linear Q is a boundary case outside the paper's assumptions.
- **The "replicator dynamics" are not a standard replicator.** They use each agent's finite-N switching gain Δ = r·b/N − c + d·(p_h − q). With linear payoffs this incentive is constant (independent of the population share x), so the dynamics only reflect the sign of Δ (go to 0 or 1 from any interior start) and add nothing beyond the exhaustive 16-profile equilibrium table.

## Run

From this folder:

```bash
python3 sim.py
python3 -m unittest -v
```

## Results (from `python3 sim.py` on this branch)

| Item | Value |
|------|-------|
| Baseline (d=0) pure NE | unique `FFFF` |
| Deposit (d=1.0, per-agent check) pure NE | unique `HHHH` |
| Paper-style collective refund, d=1.0 (hand derivation, not simulated, D_min=2) | unique `FFFF` |
| Below threshold (d=0.4) pure NE | unique `FFFF` |
| d* = (c − r·b/N)/(p_h − q) | 0.5882 |
| Sweep flip (smallest grid d > d*, step 0.05) | **0.60** |
| Replicator x0=0.5, baseline end x | 0.0000 |
| Replicator x0=0.5, deposit (d=1) end x | 1.0000 |
| Best-response attractor baseline / deposit d=1 | `FFFF` / `HHHH` |
| Optional: q=0.0, d=1.0 NE | `HHHH` |
| Optional: q=0.3, d=1.0 NE | `HHHH` |
| Optional: q=0.5, d=1.0 NE | `FFFF` (deposit too weak vs false-clear) |

Monte Carlo (20k rounds, seed 20261215, all-H, d=1.0): expected payoff 0.95000 vs sample means ≈ 0.948–0.951 per agent.
