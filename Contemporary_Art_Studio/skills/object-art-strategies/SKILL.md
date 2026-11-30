---
name: object-art-strategies
description: Generate object-art, installation and conceptual-art directions from a seed by applying named operations to things — readymade, displacement, scale shift, material substitution, function negation, casting absence, accumulation, depletion, decay, trace, instruction, institutional critique and more — with precedents, plus a chance generator (art_dice.py). Use when the artist has a seed or object and wants possible works, or says "what can I do with this object". توليد أعمال فن الشيء والتركيب من بذرة.
---

# Object-art strategies (استراتيجيات فن الشيء)

Library: `../art-idea-director/references/object-strategies.md` (28 operations in 5 families, each with precedent, question, trap). Materials: `../art-idea-director/references/materials-lexicon.md`.

## Procedure
1. **Restate the seed** (Seed Card if available) and the artist's core in one line each.
2. **Pick 5 candidate operations** that fit the seed's tension — at least one from family B (body of the object), one from C/E (time, encounter), one wild card from another family. Say why each fits in one line.
3. **Generate one concrete work per operation.** Each must specify:
   - THING: the exact object/material, with quantity and size (e.g. "340 hotel-room keycards")
   - OPERATION: the verb (from the library)
   - SITE / TIME: where and for how long
   - ENCOUNTER: what the viewer does or feels in their body
   - SECOND READING: what the viewer understands after 3 minutes that they missed in 3 seconds
4. **Shortlist 3** that keep the core and differ from each other (different families). Flag precedents and clichés for each, then hand the favourite to `precedent-and-cliche-check`.
5. Ask the artist which direction is alive; never pick for them.

## Chance mode (بالصدفة)
When the artist wants surprise or is stuck in taste, roll constraints and treat them as non-negotiable for 10 minutes:
```sh
python3 <skill-dir>/scripts/art_dice.py --n 3                 # 3 random combinations
python3 <skill-dir>/scripts/art_dice.py --lock material="salt" --lang ar
python3 <skill-dir>/scripts/art_dice.py --axes operation,site,duration --seed 42   # reproducible
python3 <skill-dir>/scripts/art_dice.py --list                # show axes and values
```
It draws one value per axis (operation, material, scale, site, duration, viewer action, constraint). Combine the roll with the seed: "If the seed had to be <operation> on <material> in <site> for <duration>, it would be…". Keep a roll that produces a real second reading; reroll the rest. (Inspired by Cage's chance operations and Eno/Schmidt's *Oblique Strategies*; the deck here is original.)

## Quality bar
- One operation done fully beats three stacked (see Combination rule in the library).
- If the work can be fully described by its title, it is a joke, not yet a work.
- Prefer operations whose material behaviour does the meaning (salt corroding, candy depleting) over operations that need a wall text to explain them.
