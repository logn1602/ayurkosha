# Held-out rows: evidence and review notes

Proposed under LABELING_CRITERIA.md v2 in 826f504 and reviewed by logn1602 on 2026-12-09.
Labels come from corpus text only (data/cache/parent_store.json with the font map applied).
No retrieval output or eval results were used.

## Review decisions (2026-12-09)

- **eval_102:** Sushruta p503 (Sutra 44, one sentence on Amalaka) is supporting evidence
  only, not passage gold. Sushruta stays a gold work through p587 (Sutra 46), which gives
  Amalaka's tastes and explains how it subdues each of the three doshas.
- **eval_120:** reworded from "eliminated" to "subdued or pacified", which is what Sushruta
  says. Gold works unchanged.
- **eval_112:** Chikitsasthana 8 (vol 2 p393 to 400, 8 parents) added as a second gold
  chapter. It covers the treatment of Bhagandara type by type, and in doing so names the
  types and their prognosis:
  - p393: "The disease admits of being divided into five different groups, of which the
    two, known as Sambukavarta and Salyaja (traumatic), should be regarded as incurable,
    and the rest as extremely difficult to cure." This is followed by the general treatment.
  - p394 to 396: "Specific Measures: in cases of the Sataponaka type all the small Vranas
    about the anus should be first incisioned", with the four forms of incision.
  - p396: "Treatment of Ushtragriva: the ulcer should first be searched with a probe ...
    an alkali should be applied"; "Treatment of Parisravi: ... cauterized with an alkali
    or with fire".
  - p397: "Treatment of Agantuka Bhagandara: the sinus in a fistula of traumatic origin
    should be carefully cut open ... and cauterized".
- **eval_107, eval_110, eval_114:** accepted as drafted.
- All other rows accepted as drafted.

## Chapter-level gold for the classical rows (2026-12-10)

The reviewer extended chapter-level passage gold to every clinical and classical row
(LABELING_CRITERIA.md 2a), so each cited Sushruta or Ashtanga Hridaya page on
eval_116 to 120 now stands for its whole chapter. Built by
`scripts/build_chapter_passages.py --write`; the clinical rows (eval_111 to 115) already
had chapter gold and come out unchanged. Evidence and gold works are unchanged.

| Row | Ashtanga Hridaya chapter | Sushruta chapter | Passages |
|---|---|---|---|
| eval_116 Svedana | Sweda-vidhi (17), p299-309, 21 parents | Cikitsa 32, vol 2 p613-619, 7 parents | 2 -> 28 |
| eval_117 Leech therapy | (not cited) | Sutrasthana 13, vol 1 p187-194, 8 parents | 2 -> 8 |
| eval_118 Agnikarma vs Kshara | Ksara-Agnikarma-vidhi (30), p445-455, 20 parents | Sutrasthana 12, vol 1 p177-186, 10 parents | 3 -> 30 |
| eval_119 Dhumapana | Dhumapana-vidhi (21), p354-360, 12 parents | Cikitsa 40, vol 2 p708-726, 20 parents | 4 -> 32 |
| eval_120 Seasonal regimen | Roganutpadaniya (4), p88-95, 13 parents | Sutrasthana 6, vol 1 p134-144, 11 parents | 4 -> 24 |

Notes: eval_119's AH span first ran to p364. Pages 361-364 hold chapter 22 (Gandusadi)
text ahead of its opening on p365, a scan defect; once their headers were fixed (25 chunks
re-embedded, 2026-12-10) the span became p354-360 and the row 32 passages instead of 40.
Its Sushruta chapter is shared with main-set eval_029 (Nasya). The labels were final
before the set was first run.

## Held-out pharmacopoeia rows: evidence (criteria v2, corpus text only)

Quotes are font-fixed parent store text (data/cache/parent_store.json, the Jul 10 build).
No retrieval output or eval run was consulted.

### eval_101 Liquorice root (Mulethi) -> api

- `api_all_volume_pdf_228_P1`: "PROPERTIES AND ACTION / Rasa : Madhura / Guṇa : Guru, Snigdha / Vīrya : Śīta"
- `api_all_volume_pdf_229_P0`: "Vipāka : Madhura / Karma : Vātapittajit, Raktaprasādana, Balya, Varṇya, Vṛṣya, Cakṣuṣya ... THERAPEUTIC USES - Kāsa, Svarabheda, Kṣaya, Vraṇa, Vātarakta"
- Synonym link (monograph p227, not gold): "English : Liquorice root ... Hindi : Mulethi, Mulathi". The question uses only the English/Hindi names on purpose.
- Rejected: AH p205 ("draksa and yastimadhu are having similar properties; ... yasti causes constipation") is a side note on exceptions, not a statement of its properties. AH p265/268/273-283 and Sushruta mentions are group lists or recipe ingredients.

### eval_102 Amalaki, rasa/virya/vipaka and tridosha action -> api, ashtanga_hridaya, sushruta

- `api_all_volume_pdf_19_P1` (fresh fruit pulp): "Rasa : Amla, Kaṣāya, Madhura, Tikta, Kaṭu / Guṇa : Rūkṣa, Laghu / Vīrya : Śīta / Vipāka : Madhura / Karma : Tridoṣajit, Vṛṣya, Rasāyana, Cakṣuṣya"
- `api_all_volume_pdf_20_P0`: "THERAPEUTIC USES - Raktapitta, Amlapitta, Prameha, Dāha"
- `api_all_volume_pdf_22_P0` (dried fruit): same Rasa/Guna/Virya/Vipaka block.
- `api_all_volume_pdf_23_P0`: "Karma : Tridoṣajit, Vṛṣya, Rasāyana, Cakṣuṣya ... THERAPEUTIC USES - Raktapitta, Amlapitta, Prameha, Dāha"
- `ashtanga_hridaya_vidyanath_illustrated_pdf_163_P0`: "Amalaki (Emblicaofficinalis): Rasa : Panca rasa except lavana. Amlarasais predominant. Guna : Guru, ruksa, sita. Virya : Sita. Vipaka : Madhura. ... mitigates pitta and kapha ... and also vata due toth e amla rasa. Good for the throat, eyes and heart."
- `ashtanga_hridaya_vidyanath_illustrated_pdf_487_P1` (dravya table): "83. Amalaki Amla rasa pradhana (all 6 execpt lavana); guru, ruksa, §ita guna; sita virya; madhura vipaka."
- `sushruta_samhita_vol_1_pdf_587_P0` (Sutra 46, fruits): "The fruit known as the Amalaka has a taste blended of the sweet, pungent and astringent ones with a shade of the bitter. It is laxative, spermatopoietic and beneficial to the eye-sight, and is capable of subduing all the three deranged humours. The Vataghna virtue ... to its acid taste; its power of subduing the Pittam, to its sweetness and coolness; ... the Kapham, to its affecting the tongue as a dry astringent substance."
- `sushruta_samhita_vol_1_pdf_503_P0` (Sutra 44): "Amalakam is cooling, and refrigerent; it subdues Pittam and Kapham and is antifat in its virtues." Short, but its own action, not a group statement. At review: supporting evidence only, not passage gold.
- Note: AH 163_P0 also holds the Bibhitaki gold of eval_002, AH 487 holds eval_009's Haritaki gold, and Sushruta 503 is eval_016's Triphala gold. Same pages, different herbs.
- Rejected: AH p84, p107, p212, p216 (seasonal diet, curd rules, amla group, exception note) and recipe mentions.

### eval_103 Arjuna, part used and indications -> api

- `api_all_volume_pdf_266_P0`: "ARJUNA (Stem Bark) Arjuna consists of the stem bark of Terminalia arjuna W.& A."
- `api_all_volume_pdf_268_P0`: "Rasa : Kaṣāya / Guṇa : Rūkṣa / Vīrya : Śīta / Vipāka : Kaṭu / Karma : Kaphahara, Pittahara, Hṛdya, Vraṇanāśana, Bhagnasandhānakara, Vyaṅgahara ... THERAPEUTIC USES - Hṛdroga, Kṣatakṣaya, Medoroga, Prameha, Vraṇa, Tṛṣṇā, Vyaṅga"
- Rejected: AH p276, p283 (gana lists), p378 ("arjuna" is an eye disease there), p443; no Sushruta statement of Arjuna's own properties found.

### eval_104 Vasa (Adhatoda vasica) -> api, ashtanga_hridaya

- `api_all_volume_pdf_220_P0` (leaf): "Rasa : Tikta, Kaṣāya / Guṇa : Laghu / Vīrya : Śīta / Vipāka : Kaṭu / Karma : Kaphapittahara, Raktasaṃgrāhikā, Kāsaghna, Hṛdya ... THERAPEUTIC USES - Kāsa, Śvāsa, Kṣaya, Raktapitta, Prameha, Kāmalā, Kuṣṭha"
- `api_all_volume_pdf_1029_P0` (root): "Rasa : Tikta, Kaṣāya Guṇa : Laghu, Snigdha Vīrya : Śīta Vipāka : Kaṭu Karma : Raktaśodhaka, Pittahara, Kaphahara, Svara Vivardhaka, Vātakṛt, Hṛdya ... THERAPEUTIC USES - Kuṣṭha, Vāta Roga, Kṛmi, Śvāsa, Kāsa, Jvara, Chardi, Meha, Kṣaya, Raktapitta, Tṛṣṇā"
- `ashtanga_hridaya_vidyanath_illustrated_pdf_144_P0`: "Vrsa (Vasa) (Adathoda vasica): Vasa does cure vomiting and cough. It is specially indicated in bleeding disorders."
- `ashtanga_hridaya_vidyanath_illustrated_pdf_484_P0` (dravya table): "35. Vasa Tikta rasa, sita virya, katu vipaka VamI & kasaghna, raktapitta hara."
- Both API monographs answer, since the question doesn't name a part.
- Rejected: AH p143 (Vasa only listed in the patola group, a group statement); Sushruta vol 1 p607 ("Atarushaka, Kiratatikta, Parpataka and Guduchi ... have a bitter taste and subdue the Pittam and Kapham", a group statement, so borderline under §2); other Sushruta hits are recipes. Caveat: "vasa" also means fat/marrow in the corpus (AH p500), so text search needs care.

### eval_105 Kutaja bark -> api

- `api_all_volume_pdf_150_P0`: "Rasa : Tikta, Kaṣāya / Guṇa : Laghu, Rūkṣa / Vīrya : Śīta / Vipāka : Kaṭu / Karma : Dīpana, Saṃgrāhī, Kaphapittaśāmaka ... THERAPEUTIC USES - Pravāhikā, Atīsāra, Jvarātisāra, Arśa, Kuṣṭha, Tṛṣṇā"
- Rejected: AH p265/268/281/490/495 (vamana, niruha, gana and skandha lists); Sushruta vol 1 p610 (Kutaja flowers in a group statement).

### Herbs considered and not used

Nimba (five API monographs for different parts, so the passage gold would be large and ambiguous), Haridra (fine, API p91; dropped to keep one English-name row), Musta, Bilva (three part monographs). Sunthi, Manjistha and Citraka monograph headings didn't match the search, probably OCR or naming variants; not pursued.

## Held-out formulation rows: evidence (eval_106 to eval_110)

Labeled from the parent store text (data/cache/parent_store.json, font-fixed) under
LABELING_CRITERIA.md v2. No retrieval output or eval results were used. Passage gold is
each monograph's span from its title to its "Important therapeutic uses" list
(`afi_monograph_spans`), minus any parent that only holds the next formulation. The
Formulary gets no ±1 page allowance, so a stray trailing parent would score a different
formulation as a hit.

### eval_106 Arjunarishta (Parthadyarishta), afi_part1 p68

- `afi_part1_pdf_68_P0`: "1 : 21 PARTHADYARISTA (Synonym : Arjunarista) (Bhaisajyaratnavali, Hrdrogadhikara ...) 1. Partha (arjuna) tvak (St. Bk.) 4.800 kg. 2. Mrdvika (draksa) (Dr. Fr.) 2.400 kg. 3. Madhitka (?1.) 960 g. ... 5. Dhataki (F1.) 960 g. 6. Guda 4.800 kg. Dosage : 12 to 24 ml. Important therapeutic uses : hrdroga; phuphphusa 1022; balaksaya; viryaksaya."
- "phuphphusa 1022" is OCR damage; the Formulary index (p488) reads "PHUPHUSA ROGA parthadyarista (synonym-arjunarista)". "Madhitka" is Madhuka flower ("मधुपुष्पस्य" in the verse).
- Note: this parent also ends the previous monograph (Draksarista), which is why it sits in the Formulary supporting sets of eval_020, 022 and 023. Supporting only, not their passage gold.
- Rejected: the Formulary index pages (p488, 501, 510) list it under diseases (index entries, §2). No Sushruta or AH passage gives this formulation.

### eval_107 Chyavanaprasha, afi_part1 p89 to 90

- `afi_part1_pdf_89_P1`: "3 : 11 CYAVANAPRASA (Carakasamhita, Cikitsasthana, Adhyaya 1 ; 62-69) बिल्वो ऽग्निमन्थ ..." (title and opening verse).
- `afi_part1_pdf_90_P0`: "... 37. Amalaka (amalaki) (Fr.) 500 in number 38. Water for decoction ... 39. Ghrta 288 g. 40. Taila (tila) (Ol.) 288 g. 41. Matsyandika 2.400 kg. 42. Madhu 288 g. 43. Tugaksiri (vamsa) 192 g. 44. Pippali (Fr.) 96 g. 45. Tvak ... 47. Patra (tejapatra)".
- `afi_part1_pdf_90_P1`: "48. Kesara (nagakesara) ... Special method of preparation : Ripe fresh amalakis are bundled in a piece of cloth ... Dosage : 12 to 24 g. Anupana : water, milk Important therapeutic uses : kasa; ३५३8३; ksataksina; svarabheda; ksaya; hrdroga; agnimandya; uroroga; vatarakta; pipasa; miutraroga, sukra dosa; jara. used as a rasayana; medhya, smrtiprada;"
- The second uses entry ("३५३8३") is illegible, so the gold answer leaves it out.
- Excluded from passage gold: `afi_part1_pdf_91_P0`. The span builder attaches it because the span ends at (p91, offset 8), but the parent holds Jirakadi Modaka.
- Supporting only in eval_023 (Kasa), not its passage gold.
- Rejected: the source is Charaka Cikitsa 1, but Charaka is excluded (unreadable text layer, §4). No Sushruta or AH Vidyanath hits for cyavanaprasa. Index pages (p434, 455, 464, 471 and others) are index entries.

### eval_108 Hingvashtaka Churna, afi_part1 p169 to 170

- `afi_part1_pdf_169_P1`: "7:37 HINGVASTAKA CURNA (Bhaisajyaratnavali. Agnimandyadirogadhikara; 37.) त्रिकटुकमजमोदा ... 1. Sunthi (Rz.) 3g 2. Marica (Fr.) ... 3. Pippali (Fr.) ... 4. Ajamoda (Fr.) ..."
- `afi_part1_pdf_170_P0`: "5. Saindhava lavana ... 6. Sveta jiraka (Fr.) 3 g. 7. Krsna jiraka (Fr.) 3 g. 8. Hingu-suddha (Exd.) 3 g. Dosage : 1 to 2 g. Anupana : ghee Important therapeutic uses : agnimandya; sula; gulma; vataroga."
- Quantities are partly OCR-damaged (and the verse makes hingu an eighth part), so the gold answer lists the ingredients without amounts.
- Supporting only in eval_020 (Grahani), not its passage gold.
- Rejected: API Hingu monograph (`api_all_volume_pdf_97_P0`) names "Hingvastaka Curna" under IMPORTANT FORMULATIONS. A listing, not the formulation's composition or uses (§2). No Sushruta or AH hits.

### eval_109 Mahanarayana Taila, afi_part1 p201 to 202

- `afi_part1_pdf_201_P0`: "8:45 MAHA NARAYANA TAILA ( Bhaisajyaratnavali, Vatavyadhyadhikara; 151-157.) विल्वाश्वगन्धा बृहती ..." (title and verses; the parent opens with the tail of the previous taila).
- `afi_part1_pdf_201_P1`: "Bilva Asvagandha Brhati Svadamistra (goksura) Syonaka Vatyalaka (bala) ... Taila (tila) Aja dugdha or Go dugdha Satavari-rasa Rasna Asvagandha ..."
- `afi_part1_pdf_202_P0`: "... 57. Karpura (Sub. Ext.) 48 g. 58. Kasmira (kunkuma) ... 59. Mrgandaja (mrgamada) 48 g. Dosage : 6 g.; used externally for nasya, abhyanga and anuvasana also. Anupana : milk, warm water Important therapeutic uses : ardita; badhiratva; pangutva; gatra kampa; manya stambha; hanu stambha; ekanga sosa; Sukraksaya; vandhyatva; siroruja, jivha stambha; dantastla; unmada; kubja; jvara; jara; karsya; snayu bhagna; asthi bhagna."
- Supporting only in eval_018 (Jvara), not its passage gold.
- Rejected: no "narayana" hits in Sushruta vols 1 to 3; AH Vidyanath hits are the preface only. Narayana Taila (8:23, p190) and Madhyama Narayana Taila (part2 8:10) are different formulations.

### eval_110 Sarpagandhaghana Vati, afi_part2 p187

- `afi_part2_pdf_187_P0`: "10:11 SARPAGANDHAGHANA VATI (Siddhayogasangraha, Bhrma - Anidra - unmadadhikara) 1. Sarpagandha (Rt.) 10 part ... Khurasani yavani (Sd.) 2 part ... Jatamamsi (Rt.) 1 part 4. Bhanga (vijaya) (Lf.) 1 part ... 6. Pippalimula curna (Rt.) 1 part ... Prepare the solid extract ... as per Rasa kriya ... The weight of each pill should be about 375 mg. Dose : 2 to 3 pills. Important therapentic use : Anidra"
- Excluded: `afi_part2_pdf_188_P0`, the next monograph (Sarvatobhadra Vati). The span builder found no uses list here because of the OCR typo "therapentic", but the text has one.
- Uniqueness: this is the only Formulary monograph with Sarpagandha as an ingredient. Other "sarpagandha" hits are the contents and index pages (p178, 347, 394, 402). Other monographs also list anidra: a taila on part1 p188 (the index on p457 names Tungadrumadi Taila), a bhasma on part1 p300, and part2 p262 (Nidrodaya Rasa). So the question names Sarpagandha to keep the answer unique.
- Rejected: index and summary pages (p394, 402) are index entries.

### Considered and not used

- Kancanara Guggulu: its only parent `afi_part1_pdf_119_P0` is eval_013's (Kaishora Guggulu) passage gold, so the rows would share a passage.
- Candraprabha Vati (part1 p237 to 238): good text, but it would make two vati rows with no taila. Kept as a spare.
- Avipattikara, Talisadya, Dasamula Kvatha, Dasamularishta, Dasamula Taila: not needed for form coverage.

## Held-out clinical rows: evidence (eval_111 to eval_115)

Labels from corpus text only (data/cache/parent_store.json, font-fixed), under LABELING_CRITERIA v2. No retrieval or eval output was used. Passage gold is the whole Sushruta chapter (§2a); all five chapters are 4 to 9 pages, under the 25-page cap. Formulary parents are in supporting_chunk_ids only, never in gold_passages.

### eval_111 Svasa: five types and curability (classification)
- Evidence: sushruta_samhita_vol_3 p340 P0: "divided into five spicific types, viz., Kshudra-Svasa, Tamaka-Svasa, Chhinna-Svasa, Maha-Svasa and Urddhva-Svasa"; p341 P0: "Kshudra-Svasa is easily curable, while the one known as Tamaka-Svasa is hard to cure, and the three remaining ones ... are regarded as incurable."
- Chapter: Uttaratantra 51, vol 3 p340 to 346, 14 parents.
- Formulary rule: does not apply (classification and prognosis question).
- Rejected: Ashtanga Hridaya Vidyanath (35 hits for svasa/dyspnoea, all as an indication or symptom in lists: p63, p92, p311 and so on; no definition or types). Sushruta Sutrasthana prognosis chapters (p380, p384, p390) mention asthma only as a fatal sign.

### eval_112 Bhagandara: five types in Sushruta (classification, names the work)
- Evidence: sushruta_samhita_vol_2 p86 P0: "give rise to the types of Bhagandaram known as Sataponaka, Ushtragriva, Parisravi, Samvukavarta and Unmargi"; p89 P0: "hard to cure, except the Sannipatah and traumatic ones, which are incurable." Pages 87 and 88 tie each type to its dosha (Ushtragriva Pitta, Parisravi Kapha, Samvukavarta all three, Unmargi bone splinter).
- Chapter: Nidanasthana 4, vol 2 p86 to 89, 4 parents. Text is glued OCR (vol 2), so this row also exercises the glued-word split.
- Formulary rule: does not apply (classification; the question also names Sushruta, §3).
- Added at review (see Review decisions): Chikitsasthana 8 p393 P0 opens "The disease admits of being divided into five different groups, of which the two, known as Sambukavarta and Salyaja, should be regarded as incurable", but does not name or describe the other three. Cikitsa 8 (p393 to 400, 8 parents) is now the second gold chapter.

### eval_113 Apasmara: treatment (Formulary rule applies)
- Evidence: sushruta_samhita_vol_3 p404 P0: "Medicinal agents and remedies to be mentioned in connection with insanity (Unmada) may be as well employed in the present disease. The use of matured clarified butter both internally and as unguents is recommended."; p405 P0: dosha-specific ghees ("Clarified butter duly cooked with goat's urine and with the decoction of Kulattha ... Dasa-mula ... in a case of the Vataja type") and Siddharthaka Ghrita (p405 P1: "proves curative in ... insanity and Apasmara").
- Chapter: Uttaratantra 61, vol 3 p402 to 407, 10 parents.
- Formulary monographs whose uses list matches 'apasmara' (the build_afi_sets.py spans): 37 monographs, 81 parents, no lost uses lists. Includes Asokarista, Kumaryasava, Candanasava, Sarasvatarista, Jatamamsyarka, Siva Gutika, Maha Yogaraja Guggulu, Saptavimsatika Guggulu, Kalyanaka, Tiktaka, Dadimadi, Dhanvantara, Pancagavya, Brahmi, Maha Kalyanaka and Maha Triphaladya Ghrta, Candanadi and Bala Taila, Svarna, Rajata, Svarnamaksika and Haritala Bhasma, several Rasa preparations, and in Part 2 Brhacchagaladya Ghrta, Sarasvata Curna, Vayucchaya Surendra Taila, Smrti Sagara Rasa, Yogaraja.
- Rejected: AH Vidyanath (8 hits: chapter list p58, nasya indications p499, glossary p519; no treatment). Sushruta Nidana 1 p65 describes Apatanaka (a Vata convulsive disorder), not Apasmara.
- Checked: the regex 'apasmara' would also match 'skandapasmara', but none of the 37 monographs matches only through Skandapasmara.

### eval_114 Hridroga: types and treatment of each (Formulary rule applies)
- Evidence: sushruta_samhita_vol_3 p286 P0: "The disease may be divided into five distinct types, of which four are Dosha-origined (viz. Vataja, Pittaja, Kaphaja, Sannipatika) and the fifth is due to the presence of worms (Krimi)"; p287 P0: Vataja treatment ("first treated with a Sneha and then made to vomit ... with a draught of the decoction of Dasa-mula"); p288 P0: Pittaja and Kaphaja treatment; p289 P0: Krimija ("Vidanga should then be internally administered, whereby the worms would be dislodged from the heart").
- Chapter: Uttaratantra 43, vol 3 p286 to 289, 7 parents. (p289 P0's stored citation reads "Chapter 10", a header oddity; the chapter builder places it in Uttaratantra 43 and the text ends that chapter.)
- Formulary monographs whose uses list matches 'hrd ?roga|hridroga|hrdaroga|hrdayaroga' (the build_afi_sets.py spans): 40 monographs, 65 parents. Includes Kumaryasava, Khadirarista, Jirakadyarista, Parthadyarista (Arjunarista), Rohitakarista, Karpuradyarka, Cyavanaprasa, Danti Haritaki, Siva Gutika, Tiktaka and Dasamulasatpalaka Ghrta, Hingvadi and Narayana Curna, Kalyana Ksara, Prabhakara Vati, Pravala, Manikya and Mukta Pisti, Svarna Bhasma, Hrdayarnava Rasa, and in Part 2 Draksasava, Punarnavadyarista, Akika Pisti and Bhasma, Nagarjunabhra Rasa, Navayasa Lauha and others.
- One LOST uses list: afi_part2_pdf_105_P0 ("... hrdroga") sits outside every parsed monograph span, so it is not in the set (same handling as build_afi_sets.py).
- Rejected: AH Vidyanath (11 hits, all indications in drug or regimen lists).

### eval_115 Ashmari: treatment (Formulary rule applies)
- Evidence: sushruta_samhita_vol_2 p384 P0: "A case of recent origin (acute) proves amenable to medicines, while an enlarged or chronic one requires surgical operations", then the Vataja ghee with Pashanabheda, Varuna, Kulattha and others; p386 P0: alkaline preparations and Trikantaka seeds in ewe's milk; p387 P0: "A physician should have recourse to ... surgical operations in cases where the above-mentioned decoctions, medicated milk, alkalies, clarified butter and Uttara-vasti ... would prove ineffective."
- Chapter: Chikitsasthana 7, vol 2 p384 to 392, 9 parents.
- Formulary monographs whose uses list matches 'asmari' (the build_afi_sets.py spans): 20 monographs, 42 parents, no lost lists. Kumaryasava, Dantyadyarista, Goksuradi and Saptavimsatika Guggulu, Traikantaka Ghrta, Brhat Saindhavadya Taila, Apamarga, Kadali, Kalyana, Palasa, Mulaka and Vasa Ksara, Candraprabha and Sukramatrka Vati, Svarnabhupati Rasa, and in Part 2 Puga Khanda, Asmarihara Kasaya Curna, Varunadi Kvatha Curna, Visnu Taila, Trivikrama Rasa.
- Considered, not added: Nidanasthana 3 (etiology and types of Ashmari) answers causes, not treatment. Uttaratantra 58 p391 (Mutraghata) only cross-refers to Ashmari remedies.
- Rejected: AH Vidyanath (13 hits, indications only).

### Diseases considered and not used
Hikka (Uttara 50; chapter body uses "hiccough", fine, but dropped to keep one row per respiratory disease), Unmada (Uttara 62), Gulma (Uttara 42), Mutraghata, Vatavyadhi, Visarpa, Kamala, Udara, Shiroroga: viable, left for later sets.

## Held-out classical rows: evidence (eval_116 to eval_120)

Labeled from parent-store text only (font map applied, criteria v2). No retrieval or eval output used.
Labeled with page-level gold, as eval_026 to eval_030 were; chapter-level since 2026-12-10 (see above). AH = Ashtanga Hridaya, Vidyanath volume (the only AH volume that counts).

### eval_116 Svedana: what it is and its main types (easy)

- `ashtanga_hridaya_vidyanath_illustrated_pdf_299_P0` (AH Sutra 17 opening): "The process which relieves stiffness, heaviness, coldness and which induces sweating is known as sveda-karma or sudation therapy. ... Sudation therapy is of four types according to Vagbhata: (a) Tapa sveda (direct heat) (b) Upanaha sveda (poultice) (c) Usma sveda (with steam) (d) Drava sveda (warm liquid)"
- `sushruta_samhita_vol_2_pdf_613_P0` (Cikitsa 32 opening): "Sveda ... may be divided into four groups such as, the application of direct heat (Tapa-sveda), fomentation (Ushma-sveda), poulticing (Upanaha sveda) and the application of heated fluids (Drava-sveda)."
- Considered, not added: AH 300_P0 (lists Caraka's 13 thermal types in notes; within ±1 anyway); AH 307_P1/308_P0 and Sushruta 618_P0/619_P0 (contraindications, not asked).

### eval_117 Leech therapy, scoped to Sushruta (medium)

- `sushruta_samhita_vol_1_pdf_187_P0` (Sutra 13 opening): "Leeches should be applied where the patient would be found to be old or imbecile, or a woman, or an infant, or a person of an extremely timid disposition, or a person of a delicate constitution, and as such is not fit to be surgically operated upon, since this mode of bleeding is the gentlest that can be possibly devised."
- `sushruta_samhita_vol_1_pdf_192_P0`: "the seat of bleeding, if not previously ulcerated, should be roughened by dusting it over with a composition of loose earth and pulverised cow dung. Then the leeches ... sprinkled over with water saturated with mustard seed and pasted turmeric ... slight incisions should be made into it in the event of their refusing to stick"
- Rejected by the scope rule (§3): AH Sutra 26 also describes leech application (AH 404_P0 to 407_P0, "Jalaukavacarana-vidhi (Procedure of leach application)"). It would be gold if the question did not name Sushruta.
- The Pitta rationale (leeches are madhura, for Pitta-vitiated blood) runs from 187_P0 into 188_P0, which is within ±1 page.

### eval_118 Agnikarma vs Kshara, and tissues (hard)

- `ashtanga_hridaya_vidyanath_illustrated_pdf_451_P0` (AH Sutra 30): "The diseases, which are not cured by the use of medicines, surgery and caustic alkalies, can be managed by thermal cautery, without any reversion. Hence thermal cautery is definitely superior to caustic alkalies. Suitable places for thermal cautery: Skin, muscles, veins, tendons, joints and bones"
- `sushruta_samhita_vol_1_pdf_177_P0` (Sutra 12 opening): "A fire (cautery) is better than an Alkali as far as its healing property is concerned. A disease burnt with fire, is cured for good and knows no recrudescence" plus the skin and flesh accessories (Pippali, goat excreta, Godanta, Shara, rod for skin; Jamvavaustha, copper or silver for flesh).
- `sushruta_samhita_vol_1_pdf_178_P0`: completes the list: honey, treacle and oil "in cauterising the disease which affects any of the veins, nerves, bones or bone-joints".
- Considered, not added: AH 452_P0 (materials for muscle and vein cautery, contraindications; within ±1 of 451).

### eval_119 Dhumapana (medicated smoking): kinds and contraindications (medium)

- `ashtanga_hridaya_vidyanath_illustrated_pdf_354_P0` (AH Sutra 21 opening): "Dhumapana is of 3 types viz. 1. Snigdha dhuma is indicated in vata disorders. 2. Madhyama dhuma indicated in vata-kapha disorders. 3. Tiksna dhuma in kapha disorders."
- `ashtanga_hridaya_vidyanath_illustrated_pdf_355_P0`: "Dhumapana ... should be contraindicated in the persons suffering from rakta-vikara, pitta roga, virikta ..., udara (ascitis), meha (diabetes), timira (cataract), urdhwanila ..."
- `sushruta_samhita_vol_2_pdf_708_P0` (Cikitsa 40 opening): "Dhuma (fumes) may be divided into five groups, viz., Prayogika ..., Snehana ..., Vairechana ..., Kasaghna (anti-cough) and Vamaniya (emetic)."
- `sushruta_samhita_vol_2_pdf_711_P0`: "Prohibitive Cases. Any kind of smoking (Dhuma-pana) is forbidden to a person afflicted with anger, fear, bereavement, fatigue ... haemorrhage (Raktapitta), alcoholism ... and in respect of infants, old and enfeebled persons"
- Not used: AH 65_P0/65_P1 (Dinacarya mention of prayogika dhumapana: a mention, not the procedure).

### eval_120 Season in which accumulated doshas are subdued (hard)

- `ashtanga_hridaya_vidyanath_illustrated_pdf_94_P1` (AH Sutra 4): "Suitable time for the elimination of vitiated dosas: The accumulated dosas of cold seasons (hemanta and sisira) should be purified in vasanta rtu. Similarly those accumulated in grisma rtu should be eliminated during varsa rtu and the dosas"
- `ashtanga_hridaya_vidyanath_illustrated_pdf_95_P0`: "accumulated in varsa rtu also should be expelled from the body during sarad rtu. By this one can avoid seasonal diseases."
- `sushruta_samhita_vol_1_pdf_139_P0` (Sutra 6): "The fundamental bodily humours ... augmented and accumulated during the rains, Hemanta and summer, should be checked as soon as they become aggravated (manifest themselves) in autumn, spring, or in the forepart of the rainy season (Pravrit)"
- `sushruta_samhita_vol_1_pdf_144_P0` (end of Sutra 6): "it is prudent to check the deranged phlegm in spring, to conquer the deranged bile in autumn, and to subdue the deranged bodily wind in the rains, before they develop themselves"
- Sushruta says "check/conquer/subdue" rather than "eliminate". At review the question was reworded to "subdued or pacified" to match; both works stay gold.
- Considered, not added: Sushruta 138_P0 (how phlegm and bile accumulate; explains the why, not asked). Ritucarya diet questions were dropped because Sushruta Sutra 6 has no diet and conduct regimen in this translation.

### Procedures considered and not drafted

- Snehana (AH 16, Sushruta Cikitsa 31): well grounded but close to the Svedana row.
- Gandusha/Kavala (AH 22, Sushruta Cikitsa 40 p723): grounded; skipped to avoid a second Cikitsa 40 row.
- Kshara karma, Siravyadha: overlap with the Agnikarma and leech rows.

