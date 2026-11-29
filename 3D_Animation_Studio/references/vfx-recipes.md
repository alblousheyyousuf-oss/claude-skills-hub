# VFX recipes — art direction and parameters

| effect | key params | art notes |
|---|---|---|
| explosion | intensity 0.5–2, size 1–3 | flash 60 kW peak decays in 0.2/1.0 s; fireball 0→0.7s scale in 0.08 s, grows to 1.5×; smoke rises with buoyancy 1.2, lingers 3–6 s; debris speed 4–14 m/s; shake 1.6×intensity; characters react 0.1–0.2 s later; sound arrives distance/343 s later |
| sparks | count 60–300, intensity, color | white-yellow core → orange; streak 0.035 (velocity-aligned); life 0.25–0.9 s; flash light 300 W for 0.1 s |
| magic orb | radius, color, light 60–200 W, activate[] | emission 25, aura volume, 60 orbiting motes; pulse 0.8–1.05; surge = 12× light + shockwave ring + 150 sparks |
| lightning | t, from, to, intensity | 3 stutters over 0.4 s; sky/sun flash; bolt visible 2–6 frames; thunder delay = dist/343 (1 km ≈ 3 s) |
| ground impact | intensity | dust ring (flat spread, drag 2.2), small debris > 0.8 |
| fracture | pieces 12–40, force 40k–150k N (default 90k), radius 3–5 | Voronoi bisect; Bullet convex hulls; friction 0.7, restitution 0.15; bake → keys |
| fire | size, intensity | volumetric puffs (buoyant), embers, flickering light 600 W × size (noise 11 Hz, 35 %) |
| rain | count 2000–6000 (film), radius | streaks 8–9 m/s, slight slant with wind; add wet look by lowering roughness of set materials |
| dust motes | count 200–600, glow 1–3 | visible only in light shafts with fog; slow turbulence |
Cost ranking (CPU Cycles): fog/volumes ≫ many emissive particles > debris > sparks.
