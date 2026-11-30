# سجلّ البحث — Research log (2026-11-30)

## المنهج
- بحث في كود GitHub عن ملفات `SKILL.md` بـ28 استعلاماً: contemporary art، conceptual art، artist statement، art critique، installation art، curator exhibition، art direction ideation، creative brainstorming، oblique strategies، sculpture artist، readymade، found object، site-specific، art proposal، open call، artistic concept، lateral thinking، relational aesthetics، art theory، biennale، art residency، performance art، artistic research، art concept generator، Hassan Sharif، Arab art، sketchbook… + بحث ويب موسّع.
- فُحص قرابة 40 مستودعاً: قراءة النص الفعلي للمهارة، الرخصة، النجوم، آخر تحديث.
- معايير القبول: (1) تفيد التفكير الفني لا الإنتاج التجاري، (2) جودة منهجية حقيقية لا قوالب عامة، (3) رخصة تسمح بالنسخ، (4) لا تكرار مع غيرها.

## الخلاصة
المتوفر في GitHub قوي في **التفكير الجانبي العام** و**النقد** و**مهام الفنان العملية** (بيان، معرض، طلبات). لا توجد مهارة تغطي **فن الشيء** والعمليات المفاهيمية على المادة، ولا فحص الأسبقية والكليشيه، ولا التفكير بالمادة، ولا الموقع والأداء، ولا السياق الخليجي. لذلك كُتبت 16 مهارة من الصفر، واختيرت المهارات الخارجية لتكملها لا لتكرّرها.

## ما نُسخ (vendor) ولماذا
| المصدر | ★ | الرخصة | المأخوذ | السبب |
|---|---|---|---|---|
| danium/lateral-thinking | 340 | MIT | 10 مهارات | أفضل حزمة تفكير جانبي: موجّه يشخّص الانسداد + 8 تقنيات بمراجعها |
| oaustegard/claude-skills | 421 | MIT | generative-thinking | انضباط "حركة واحدة ملتزمة" ضد التثبيت |
| yamatakeru/art-critique-skills | 0 | MIT | art-critique | إطار نويل كارول + 15 نظرية نقدية، مكتوب جيداً |
| sethmblack/paks-skills | 10 | MIT | 4 من ~3000 | بطاقات منهجية فنية (الجاهز، الصدفة، الشكل الكامن، النقد الجمالي)؛ الباقي شخصيات عامة |
| Lixxx1/AffectLens | 23 | MIT | 56 حركة (كمكتبة مراجع) | تاريخ حركات موثّق بمصادر (Tate، MoMA)؛ حُوّلت إلى ملفات تُقرأ عند الحاجة لتوفير التوكينز |
| lerarussia/valeria-ai-art-skills | 3 | CC BY-NC-SA 4.0 | 6 من 9 | مهارات قيّمة عملية للطلبات والدعوات؛ **غير تجاري** |
| hermes-hq/hodios-dist | 2 | CC0 | 2 | بيان الفنان بلا لغة متكلّفة، وتخطيط معرض |
| wonsukchoi/domain-experts | 30 | MIT | fine-artist, curator | حكم مهني حقيقي (تسعير، عقود، مصدر المقتنيات) |

## ما أُشير إليه فقط ولماذا
| المصدر | السبب |
|---|---|
| joonhyungbae/art-project (`art-ideation`) | ممتازة فكرياً لكن CC BY-NC وتعتمد على مجلدات مشتركة كبيرة؛ تُثبّت كإضافة مستقلة |
| smixs/creative-director-skill (327★، CC-BY) | قوية لكنها للإعلانات (مرجعية كان) لا للفن المعاصر |
| m4bwav/artwright | تعتمد على منظومة أدوات أخرى (historywright…) |
| human-avatar/skills-for-humanity | تقنيات إبداع كثيرة متداخلة مع danium |
| previousdolphin/coca-skills (Church of Conceptual Art) | بلا رخصة — لا يجوز النسخ |
| jakedahn/oblique-skill | بلا رخصة، وبطاقات Oblique Strategies محفوظة الحقوق لإينو وشميت؛ كتبنا نرداً أصلياً بدلاً منها |
| mediabubble-adv/mediaBubble `arabic-art` | المستودع بلا رخصة؛ مركّز على الزخرفة الإسلامية |
| FerroxLabs/murage (art-critic، gallery-exhibition-planner…) | AGPL-3.0 وجزء من منتج أكبر |
| ubeann/skills `art-critique` | للرسوم التجارية والتمائم |
| brycewang-stanford/Awesome-Journal-Skills `october` | للنشر الأكاديمي فقط |
| Tibsfox/gsd-skill-creator (art examples) | رخصة غير واضحة، محتوى تعليمي عام |
| a5c-ai/babysitter (curatorial-research) | مرتبطة بإطار babysitter |
| Pardesco/algorithmic-art-skill، anthropics algorithmic-art/canvas-design | للفن التوليدي بالكود؛ الأخيرتان موجودتان أصلاً في `vendor/anthropics__skills` |

## تنبيه على الحقائق
المكتبة المشتركة تذكر أعمالاً وفنانين وتواريخ من المعرفة العامة. المهارات تطلب التحقق (بحث ويب) قبل وضع أي مرجع في نص منشور أو طلب رسمي.

## الصيانة
لتحديث مصدر منسوخ: استنسخه، قارن بـ`SOURCE.md` (رقم الـcommit)، وانسخ فوقه مع الإبقاء على `LICENSE`. أعد تشغيل فحص التصادم في الأسماء:
```bash
find . -name SKILL.md -not -path './.git/*' | xargs -n1 dirname | xargs -n1 basename | sort | uniq -d
```
