---
name: idea-bank
description: Keep a personal bank of art ideas as Markdown cards in the artist's own folder — save seeds and concepts, tag by operation/material/site/status, search, list, and cross two old ideas at random to find hybrids (idea_bank.py, standard library). Use when the artist wants to save, find, revisit, combine or review their ideas, or says "add this to my ideas". بنك الأفكار الفنية: حفظ وبحث ودمج.
---

# Idea bank (بنك الأفكار)

Cards are plain Markdown with a small header, stored in `ideas/` (or `$IDEA_BANK`) inside the artist's project — readable without any tool and easy to keep in git.

```sh
B=<skill-dir>/scripts/idea_bank.py
python3 $B new "Salt clock" --seed "the salt line after the flood" --operation "decay" --material salt --site "gallery floor" --tags water,memory
python3 $B list                      # all cards, newest first, with status
python3 $B list --status seed        # seed | developing | ready | made | dropped
python3 $B search salt               # full-text search
python3 $B show salt-clock
python3 $B status salt-clock developing
python3 $B cross                     # two random cards → a hybrid prompt
python3 $B cross --tag water --seed 4
```
`--dir PATH` overrides the folder. Card body sections (seed, concept, precedents, materials, open questions, log) are filled by hand or by the other skills.

## When the artist adds an idea in conversation
1. Ask for or infer a short title; confirm before writing.
2. Fill what is known (seed, operation, material, site); leave the rest empty, never invent.
3. After `precedent-and-cliche-check` or `studio-crit`, append findings under the card's **Log** with the date.

## Review ritual (monthly)
`list --status seed` → pick 3 old seeds → run `cross` once → decide for each: develop / keep sleeping / drop (dropped cards stay, marked `dropped`; old ideas often return).
