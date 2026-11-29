---
name: token-efficiency-manager
description: Use for any long or multi-stage 3D/animation/audio job, or when context is large or costs matter: picks the cheapest viable execution path, keeps state in files, compacts outputs, and decides when to start a fresh session.
---
# Token-Efficiency Manager

Goal: spend tokens on creative judgement, not on re-reading, re-deriving or printing data. Quality is never traded away.

## Rules (always)
1. **Scripts over reasoning.** If a `studio` command exists, run it. New repetitive logic → add a script, then call it.
2. **Summaries over data.** Commands print ≤ 20 lines; full data is in JSON (build/events.json, qc/qc.json, logs/). Read a file only to answer a specific question, and only the part you need (`python3 -c` to extract a field; `grep`; `sed -n`).
3. **One image, not many.** Look at contact sheets (`*_sheet.jpg`, ≤1024 px). Never open individual frames unless diagnosing a single frame.
4. **Cheap tier first.** storyboard → animatic → look (sampled) → draft/final. Never final-render to "see what happens".
5. **State in files, not in context.** `studio decide <p> "…"`, `studio task <p> "…"`, `studio state <p>`. Decisions written once are never re-argued.
6. **No re-research.** Check `studio registry <query>` and $H/references/RESEARCH.md before searching the web; add new findings there (one line each).
7. **Batch independent calls** in one turn; chain dependent shell steps with `&&` in one call.
8. **Edit, don't rewrite.** Change sequence.json with small edits (or a 5-line python patch), never re-emit the whole file.
9. **Subagents only for genuinely parallel, independent research**; never to read files you will need yourself.
10. **Logs:** on failure the CLI prints a compacted traceback; open the log only if that is insufficient (`tail -n 40`).

## Session strategy
| signal | action |
|---|---|
| conversation long, new production stage starting | `studio handoff <p>` → recommend a fresh session that starts from HANDOFF.md |
| repeated fix-render-look loops | batch several fixes per iteration; re-run only the affected stage (`studio build` skips if unchanged) |
| big asset (>50 MB) | inspect once (cached), never print hierarchy |
| unknown API detail | $H/references/blender-5x-api-notes.md first, then a 5-line probe script, not docs browsing |

## Cost audit
`python3 <hub>/skills/session-economy/scripts/session_cost.py <session.jsonl>` (existing hub tool) shows where tokens went.
Budget heuristic: a 60 s film should take ≤ ~15 tool calls per iteration once the spec exists.
