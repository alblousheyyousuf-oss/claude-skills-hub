# QC thresholds (edit in code where noted)

| check | threshold | where |
|---|---|---|
| subject out of frame | WARN any, FAIL > 50 % of samples | qc_scene.py |
| occlusion | ray to head/chest/hips hits a non-subject, non-volume mesh ≥ 2 samples | qc_scene.py |
| foreground actor | another actor nearer than the subject covering > 30 % of frame | qc_scene.py |
| lens clutter | mesh bounding sphere within 0.6 m of camera | qc_scene.py |
| headroom (top of head → frame top) | close −0.12…0.12, medium_close −0.02…0.16, medium 0.02…0.20, medium_wide 0.03…0.25, full 0.03…0.30 (±tolerance) | HEADROOM |
| camera rotation | > 60°/s (except whip) | qc_scene.py |
| foot sliding | planted p95 > 0.15 m/s | qc_scene.py |
| foot penetration | ankle below 0.6 × ankle height | qc_scene.py |
| walk physics | Froude > 0.5 or cadence > 2.7 steps/s (run > 3.8) | anim_character.py |
| black frame | mean luma < 0.02 | image_qc.py T |
| clipped highlights | > 4 % pixels ≥ 0.985 (flash frames exempt) | image_qc.py |
| crushed blacks | > 35 % pixels ≤ 0.015 | image_qc.py |
| fireflies | > 25 isolated hot pixels per 320 px frame | image_qc.py |
| flicker | luma jump > 0.06 not at cut/flash | image_qc.py |
| frozen run | ≥ 8 consecutive frames with mean diff < 0.0015 | image_qc.py |
| cut detection | diff > max(0.04, 4× local median) or hist > max(0.12, 4× local median) | image_qc.py |
| loudness | |LUFS − target| > 1 | cli.py qc |
| true peak | > −0.9 dBTP | cli.py qc |
| A/V sync | < 80 % of matched contact events within 1 frame | analysis.sync_check |
