# Animation principles → studio parameters, with real-world data

| principle | how to get it here |
|---|---|
| squash & stretch | stylised only: scale keys on props (procedural-animation); rigs keep volume |
| anticipation | 0.2–0.4 s preparatory action (look_at before turn, crouch in jump = built in, strike anticipation 0.18–0.3) |
| staging | shot choice + lighting separation; one idea per shot |
| straight-ahead / pose-to-pose | procedural (straight-ahead physics) + keyed layers (pose-to-pose) |
| follow-through & overlap | spring chains, react decay, arms lagging body (built in) |
| slow in/out | eased velocity profiles in all moves and locomotion |
| arcs | swing trajectories, IK reach paths, camera orbits |
| secondary action | breathing, blinks, cape, head micro-motion, look_at while walking |
| timing | durations below |
| exaggeration | intensity params (react, strike, explosion), camera shake |
| solid drawing | silhouettes: three-quarter camera angles, avoid tangents |
| appeal | clear poses, rim lighting, readable timing |

## Human motion data (adult, leg length ≈ 0.9 m)
walk 1.2–1.5 m/s, cadence 1.7–2.1 steps/s, step 0.6–0.8 m, pelvis vertical excursion 3–5 cm · brisk 1.8 m/s ·
walk→run transition Froude v²/(gL) ≈ 0.5 (≈ 2.1 m/s) · jog 2.5–3.5 m/s, run 4–6 m/s, sprint 7–10 m/s, run cadence 2.6–3.2 steps/s ·
jump: standing vertical 0.4–0.6 m, airtime t = 2√(2h/g) ≈ 0.6 s for 0.45 m · kneel down 0.8–1.2 s · turn 180° in place 0.8–1.2 s (2–3 steps) ·
startle reaction latency 0.1–0.2 s, peak 0.15 s, settle 0.5–1 s · punch: wind-up 0.15–0.3 s, strike 0.08–0.12 s, recover 0.3–0.5 s ·
blink every 2–6 s, 0.1–0.15 s long · giants (3 m+): slower cadence (scale time by √(scale)), heavier impacts (weight 2–3).
