# Eval Relabel Review

**Status: reviewed by logn1602 on 2026-10-29. All 30 rows approved**, eval_003 and eval_008 after
a re-check (see the section below). Every row carries provenance
`agent-proposed from corpus text, human-reviewed` with `reviewed_by: logn1602`. Labels follow
[`LABELING_CRITERIA.md`](LABELING_CRITERIA.md) **v2**.

Reviewer decisions so far (these are the reviewer's, not row approvals):
- The **v2 Formulary rule**
  (for treatment/management questions, the Formulary is gold when it has formulation monographs
  indicated for the disease). 7 rows were re-checked and gained `afi` under it; `eval_024`
  stays Sushruta-only because the question names Sushruta.
- `eval_017` was reworded by the reviewer to "Which classical formulations are indicated for Amavata?" (gold: Formulary).
- All other rows are the agent's v1 proposals, approved in the reviewer's row review on 2026-10-29.
- eval_003 and eval_008 were re-checked at the reviewer's request and decided as recorded below.
- Evidence came from plain text search of the corpus (parent chunks), never from retrieval or eval
  output. Formulary evidence for the labels was a monograph whose title and "Important therapeutic
  uses" list sit in the same chunk. The supporting sets for the treatment rows now hold whole
  monographs instead (see "Complete Formulary supporting sets" below).
- Supporting ids are **parent chunk ids**, also stored per item in `provenance.supporting_chunk_ids`.
  The passage metric scores against `gold_passages`. For eval_018–023 and eval_025 that holds only
  Sushruta: their Formulary sets are work-level evidence. For eval_018–025 it is the whole chapter of
  each cited page (`gold_chapters`; LABELING_CRITERIA.md §2a).
- **19/30** questions changed label versus the original (bm25-keyword-evidence) set.

| ID | Question | Previous gold | Applied gold | Reason | Supporting chunk ids | Notes |
|---|---|---|---|---|---|---|
| eval_001 | What are the Rasa, Guna, Virya, and Vipaka of Ashwagandha? | afi, api | api | API monograph gives Rasa/Guna/Vīrya/Vipāka/Karma; AFI only lists it as an ingredient; no classical work describes its properties. | `api_all_volume_pdf_40_P0` |  |
| eval_002 | What are the Rasa, Guna, Virya, and Vipaka of Bibhitaka? | api | api, ashtanga_hridaya | API monograph + AH Sūtrasthāna dravya section gives Vibhītakī rasa/guna/vīrya/vipāka; AFI only uses it as an ingredient. | `api_all_volume_pdf_57_P0`<br>`ashtanga_hridaya_vidyanath_illustrated_pdf_163_P0` | SS vol1 p535 describes Vibhītaka *oil*, not the fruit. |
| eval_003 | What are the properties and therapeutic actions of Pippali? | afi, sushruta | api, ashtanga_hridaya, sushruta **(re-checked)** | API monograph + AH gives Pippalī (fresh/dry) rasa/guna/vīrya/vipāka; SS Sūtrasthāna 46 p599 gives fresh vs dried Pippalī (added on re-check); AFI is ingredient lists. | `api_all_volume_pdf_959_P0`<br>`ashtanga_hridaya_vidyanath_illustrated_pdf_164_P0`<br>`ashtanga_hridaya_vidyanath_illustrated_pdf_488_P0`<br>`sushruta_samhita_vol_1_pdf_599_P0` | Reviewer re-check: SS Sūtrasthāna 46 p599 gives Pippalī fresh vs dried properties, so `sushruta` was added. |
| eval_004 | What are the therapeutic actions of Punarnava? | afi | api | API Rakta/Śveta-punarnavā monographs give properties and karma; others only mention it in groups or recipes. | `api_all_volume_pdf_724_P0`<br>`api_all_volume_pdf_1295_P1` | SS vol1 p604 gives potency/taste of Punarnavā *leaves* jointly with other pot-herbs (group-level). |
| eval_005 | What is the classical action of Brahmi described as Medhya? | afi | api, sushruta | API Brāhmī karma lists Medhya; SS Cikitsā Brāhmī-ghṛta rasāyana describes the memory/intellect-promoting action. | `api_all_volume_pdf_278_P0`<br>`sushruta_samhita_vol_2_pdf_580_P0` |  |
| eval_006 | What are the properties of Gokshura and its action on the urinary system? | sushruta, api | api | API Gokṣura (root, fruit) monographs give properties and urinary karma (mūtrakṛcchra, aśmarīhara, vastiśodhana). | `api_all_volume_pdf_78_P0`<br>`api_all_volume_pdf_80_P0` | AH p166/p488 give properties of laghu-pañcamūla as a group, Gokṣura included. |
| eval_007 | What are the properties and actions of Guduchi? | sushruta | api | API Guḍūcī monograph gives properties and karma; SS/AH only name it in groups and recipes. | `api_all_volume_pdf_84_P0` | SS vol1 p607: bitter taste/doṣa action of a group of herbs incl. Guḍūcī. |
| eval_008 | What are the properties and actions of Shatavari? | sushruta, api | api, sushruta **(re-checked)** | API Śatāvarī monograph; SS Sūtrasthāna 46 gives Śatāvarī-specific taste and action. | `api_all_volume_pdf_984_P0`<br>`sushruta_samhita_vol_1_pdf_614_P0` | Reviewer re-check, option (a): SS p614 describes the root (Bulb group), so it stays in; AH p149 describes only the sprouts, so it stays out. |
| eval_009 | What are the Rasa and Vipaka of Haritaki? | afi, sushruta | api, ashtanga_hridaya | API Harītakī monograph + AH dravya list gives Harītakī rasa and madhura vipāka explicitly. | `api_all_volume_pdf_93_P0`<br>`ashtanga_hridaya_vidyanath_illustrated_pdf_487_P0` | SS vol1 p503 gives the collective taste of Triphalā, not Harītakī alone. |
| eval_010 | What are the ingredients and indications of Yogaraja Guggulu? | afi | afi | AFI monograph gives ingredients, dose and therapeutic uses; API only lists it as an "important formulation". | `afi_part1_pdf_121_P0` |  |
| eval_011 | What are the ingredients and dose of Amavatari Rasa? | afi | afi | AFI monograph (Bhaiṣajya Ratnāvalī, Āmavātādhikāra) gives ingredients and dose; no other work has it. | `afi_part2_pdf_234_P0` |  |
| eval_012 | What are the ingredients of Sitopaladi Churna and what is it used for? | afi, sushruta | afi | AFI monograph gives ingredients and uses; SS never mentions it (later Śārṅgadhara formulation); API only lists the name. | `afi_part1_pdf_168_P0` |  |
| eval_013 | What is Kaishora Guggulu used for? | sushruta, afi | afi | AFI monograph gives ingredients and uses; SS never mentions it (Bhaiṣajya Ratnāvalī formulation). | `afi_part1_pdf_119_P0` |  |
| eval_014 | What is the principal herb and indication of Rasnadi Kwatha Churna? | afi | afi | AFI gives Rāsnādi Kvātha Cūrṇa (Sahasrayoga) with Rāsnā as the lead ingredient, plus the Mahā variant. | `afi_part1_pdf_112_P0` |  |
| eval_015 | What is Vyoshadi Guggulu indicated for? | sushruta, afi | afi | AFI monograph gives ingredients and uses; its source (AH Cikitsā 21) is not in the English AH volumes; SS never mentions it. | `afi_part1_pdf_122_P0` | AH p262 "Vyoṣādi yoga" is a different obesity preparation. |
| eval_016 | What are the three ingredients of Triphala and its uses? | sushruta, afi | afi, sushruta | AFI Triphalā Cūrṇa gives ingredients, dose and uses; SS defines the Triphalā group and its actions. | `afi_part1_pdf_162_P0`<br>`sushruta_samhita_vol_1_pdf_442_P0`<br>`sushruta_samhita_vol_1_pdf_503_P0` | AH p62 lists Triphalā ingredients only as a tooth-cleaning paste. |
| eval_017 | Which classical formulations are indicated for Amavata? | afi | afi **(reworded)** | Reworded by reviewer. AFI monographs list Āmavāta in their therapeutic uses: Āmavātāri Rasa, Rāsnādi Kvātha Cūrṇa (4:27; its uses list is in the next chunk), Vātāri Guggulu, Vāsāguḍūcyādi Kvātha Cūrṇa, Vyoṣādi Guggulu, Ānandabhairava Rasa, Nimbādi Cūrṇa. | `afi_part2_pdf_234_P0`<br>`afi_part1_pdf_112_P1`<br>`afi_part1_pdf_122_P1`<br>`afi_part1_pdf_113_P0`<br>`afi_part1_pdf_122_P0`<br>`afi_part1_pdf_310_P0`<br>`afi_part1_pdf_164_P0` | Yogarāja Guggulu (p121) is drawn from Bhaiṣajya Ratnāvalī's Āmavātādhikāra, but its uses line is OCR-garbled, so it isn't cited. |
| eval_018 | What is the initial line of treatment for Jwara (fever) in Ayurveda? | sushruta | sushruta, afi **(v2 rule)** | SS Uttara-tantra 39 gives the general line of fever treatment incl. fasting (laṅghana) and when it is prohibited. AFI: formulations indicated for Jvara (e.g. Amrtarista, Vasavaleha) count under the v2 rule. | `sushruta_samhita_vol_3_pdf_203_P0`<br>`sushruta_samhita_vol_3_pdf_204_P0`<br>`afi_part1_pdf_58_P0`<br>`afi_part1_pdf_97_P1` | AFI/API list Jvara only as an indication. AFI added by the v2 rule (question asks for treatment). |
| eval_019 | How is Prameha classified and managed in Ayurveda? | api | sushruta, afi **(v2 rule)** | SS Nidāna 6 classifies Prameha; SS Cikitsā 11–12 gives management; API only lists it as a therapeutic use. AFI: formulations indicated for Prameha (e.g. Triphala Curna, Rasasindura) count under the v2 rule. | `sushruta_samhita_vol_2_pdf_100_P0`<br>`sushruta_samhita_vol_2_pdf_427_P0`<br>`sushruta_samhita_vol_2_pdf_434_P0`<br>`afi_part1_pdf_162_P0`<br>`afi_part1_pdf_264_P0` |  |
| eval_020 | What is the cause and treatment of Grahani in Ayurveda? | afi, sushruta | sushruta, afi **(v2 rule)** | SS Uttara-tantra 40 gives causes, doṣa types, treatment and diet for Grahaṇī; AFI only lists it as an indication. AFI: formulations indicated for Grahaṇī (e.g. Nyagrodhadi Kvatha Curna, Patolamuladi Kvatha Curna) count under the v2 rule. | `sushruta_samhita_vol_3_pdf_256_P0`<br>`sushruta_samhita_vol_3_pdf_257_P0`<br>`afi_part1_pdf_109_P0`<br>`afi_part1_pdf_109_P1` |  |
| eval_021 | How is Atisara (diarrhoea) treated according to its stage? | afi, sushruta | sushruta, afi **(v2 rule)** | SS Uttara-tantra 40 gives the types and stage-wise treatment of Atisāra (incl. āma); AFI only lists it as an indication. AFI: formulations indicated for Atisāra (e.g. Mustakaranjadi Kvatha Curna, Balacaturbhadrika Curna) count under the v2 rule. | `sushruta_samhita_vol_3_pdf_253_P0`<br>`afi_part1_pdf_112_P0`<br>`afi_part1_pdf_165_P1` |  |
| eval_022 | What is the Ayurvedic approach to Pandu (anaemia)? | afi | sushruta, afi **(v2 rule)** | SS Uttara-tantra 44 (Pāṇḍu-roga pratiṣedha) gives etiology and treatment; AFI only lists it as an indication. AFI: formulations indicated for Pāṇḍu (e.g. Draksavaleha, Punarnavadi Kvatha Curna) count under the v2 rule. | `sushruta_samhita_vol_3_pdf_290_P0`<br>`sushruta_samhita_vol_3_pdf_296_P0`<br>`afi_part1_pdf_92_P1`<br>`afi_part1_pdf_110_P0` |  |
| eval_023 | How is Kasa (cough) treated in Ayurveda? | afi, sushruta | sushruta, afi **(v2 rule)** | SS Uttara-tantra 52 (Kāsa pratiṣedha) gives etiology, classification and treatment. AFI: formulations indicated for Kāsa (e.g. Vasavaleha, Punarnavadi Kvatha Curna) count under the v2 rule. | `sushruta_samhita_vol_3_pdf_347_P0`<br>`afi_part1_pdf_97_P1`<br>`afi_part1_pdf_110_P0` | AH p91 covers suppressing the urge to cough, not treating Kāsa. |
| eval_024 | What are the four therapeutic modalities for Arsha (haemorrhoids) in Sushruta? | sushruta, ashtanga_hridaya | sushruta | SS Cikitsā 6 names the four modalities (medicine, kṣāra, cautery, surgery); the question is Sushruta-specific. | `sushruta_samhita_vol_2_pdf_371_P0` | AH p449 describes only kṣāra application in Arśas. |
| eval_025 | How is Kushtha (skin disease) managed in classical Ayurveda? | sushruta | sushruta, afi **(v2 rule)** | SS Nidāna 5 classifies Kuṣṭha; SS Cikitsā 9–10 gives management (e.g. khadira regimen); AFI only lists it as an indication. AFI: formulations indicated for Kuṣṭha (e.g. Patolamuladi Kvatha Curna, Kancanara Guggulu) count under the v2 rule. | `sushruta_samhita_vol_2_pdf_415_P0`<br>`sushruta_samhita_vol_2_pdf_416_P0`<br>`afi_part1_pdf_109_P1`<br>`afi_part1_pdf_119_P0` |  |
| eval_026 | What is Vamana Karma and when is it indicated? | ashtanga_hridaya | ashtanga_hridaya, sushruta | AH Sūtrasthāna 18 lists the indications for emesis; SS Cikitsā 33 gives the vamana procedure and indications. | `ashtanga_hridaya_vidyanath_illustrated_pdf_311_P0`<br>`sushruta_samhita_vol_2_pdf_621_P0` |  |
| eval_027 | What is Virechana Karma and what does it eliminate? | ashtanga_hridaya | ashtanga_hridaya, sushruta | AH Sūtrasthāna 18 defines virecana and what it eliminates; SS Cikitsā 33 gives the purgation procedure. | `ashtanga_hridaya_vidyanath_illustrated_pdf_310_P0`<br>`sushruta_samhita_vol_2_pdf_625_P0` |  |
| eval_028 | Why is Basti considered the foremost treatment for Vata? | sushruta | sushruta, ashtanga_hridaya | SS Cikitsā 35 holds vasti the best of all measures and explains why; AH Sūtrasthāna 1 names vasti the best treatment for Vāta. | `sushruta_samhita_vol_2_pdf_645_P0`<br>`ashtanga_hridaya_vidyanath_illustrated_pdf_53_P0` |  |
| eval_029 | What is Nasya Karma and for which disorders is it used? | ashtanga_hridaya, sushruta | ashtanga_hridaya, sushruta | AH Sūtrasthāna 20 gives the nasya types and indications; SS Cikitsā 40 gives the kinds of nasya and doses. | `ashtanga_hridaya_vidyanath_illustrated_pdf_345_P0`<br>`sushruta_samhita_vol_2_pdf_714_P0` |  |
| eval_030 | What does Dinacharya (daily regimen) include in Ayurveda? | ashtanga_hridaya, sushruta | ashtanga_hridaya, sushruta | AH Sūtrasthāna 2 (Dinacaryā) and SS Cikitsā 24 (hygiene: tooth-brushing, collyrium, etc.) both cover the daily regimen. | `ashtanga_hridaya_vidyanath_illustrated_pdf_62_P0`<br>`sushruta_samhita_vol_2_pdf_535_P0`<br>`sushruta_samhita_vol_2_pdf_536_P0` | SS never uses the word "dinacharya" but covers the topic in full. |

## Re-check requested by the reviewer: eval_003, eval_008 (decided 2026-10-29)

Both re-checks are in Sushruta Sūtrasthāna ch. 46 (vol 1, pp. 558–660), found by plain text search.

**eval_003 (Pippalī, properties).** Present. In the "spices and herbs" group, p599
(`sushruta_samhita_vol_1_pdf_599_P0`): *"the unripe or immature Pippali is heavy of digestion,
sweet in taste, cooling in potency and generates Kapham. Dried Pippali subdues the Vayu and Kapham,
acts as a spermatopoietic and slightly soothes the Pittam."* This is a Pippalī-specific fresh-vs-dry
entry, the same kind as AH p164/p488. Per the reviewer's rule, the action would be to **add
`sushruta`** with that chunk id.

**eval_008 (Śatāvarī, properties).** The SS passage (pp613–614, `sushruta_samhita_vol_1_pdf_614_P0`)
is in **"The Bulb Group … edible bulbous plants (Kandas)"** and describes the **root (tuber)**:
*"The Shatavari has a sweet and bitter taste and is spermatopoietic. It subdues the Vayu and Pittam,
the one belonging to the large-sized species being palatable and appetising and tonic. The latter
improves the intellect and proves curative in cases of mesenteric diarrhoea (Grahani) and piles, and
is spermatopoietic, rejuvenating, restorative, and cooling in its potency."* One more sentence covers
the sprouts: *"The under-sprouts of this creeper (large-sized Shatavari) have a bitter taste and subdue
the Pittam and Kapham."* AH p149 (`ashtanga_hridaya_vidyanath_illustrated_pdf_149_P0`) is
**sprouts only**, as a vegetable: *"Sprouts of satavari … tikta rasa and aphrodisiac … mitigates all the
three dosas."*

So the two passages aren't the same case: SS describes the root, the part the API monograph covers
("Satavari (Rt.)"), plus a sentence on sprouts; AH describes only the sprouts. Options:
(a) keep as proposed, SS in (root) and AH out (sprouts); (b) both in (diet-chapter descriptions
count); (c) both out (diet-chapter food descriptions don't count).

## Complete Formulary supporting sets (v2-rule rows and eval_017)

**Rebuilt 2026-10-29 with whole monographs.** The reviewer asked for this rule. The per-question lists
below are rule-generated and not yet reviewed.

The Formulary part of each set is every parent chunk of every monograph whose "therapeutic uses"
list names the disease. Monograph boundaries come from `afi_monograph_spans`
(`src/ingestion/context_headers.py`) and are inclusive:
- A formulation runs from its parsed title to the next parsed title, across pages.
- An orphan or misplaced citation never ends it, so the title and its uses list stay together
  when they fall in different chunks or on different pages (4:27 Rasnadi Kvatha Curna, title in
  P0, uses list in P1).
- It stops early only before a new group's introduction or before the back matter, and always
  after its uses list.

Uses lists are read up to the next field (Dosage, Anupana, …) or title. That catches lists the
two-column layout interleaved with ingredient lines. Source references ("…Jvaradhikara…") and
ingredient names (the herb "Kustha (Rt.)") are cut out first, and the uses list alone decides:
a disease word inside a title no longer counts. Rebuild with `python scripts/build_afi_sets.py`
(add `--write` to update the dataset); it runs offline. Non-AFI ids (Sushruta passages) are kept.

| ID | Disease | AFI chunks before (same-chunk rule) | AFI chunks now | Monographs | of which † | Lost lists | Other supporting ids |
|---|---|---|---|---|---|---|---|
| eval_017 | Amavata | 9 | 51 | 29 | 2 | 0 | 0 |
| eval_018 | Jvara | 60 | 258 | 160 | 3 | 1 | 2 |
| eval_019 | Prameha | 18 | 174 | 85 | 0 | 0 | 3 |
| eval_020 | Grahani | 30 | 167 | 92 | 1 | 0 | 2 |
| eval_021 | Atisara | 26 | 99 | 60 | 1 | 0 | 1 |
| eval_022 | Pandu | 32 | 187 | 99 | 2 | 0 | 2 |
| eval_023 | Kasa | 41 | 225 | 131 | 2 | 1 | 1 |
| eval_025 | Kustha | 19 | 155 | 81 | 5 | 0 | 2 |

The sets grow because they now hold whole monographs, monographs whose title and uses list sit
in different chunks, and interleaved lists. The one id dropped (eval_020, `afi_part2_pdf_87_P0`)
was a false positive: "Mutrasangrahaniya Kasaya Curna" matched *grahani* inside its title, and its
uses list is "bahumutra, prameha".

**†** The span holds more than one uses list, and the one naming the disease is not the first. A
title inside the span was not parsed, so this list may belong to an untitled formulation in the
span: for example, the second list in 5:6 Maha Yogaraja Guggulu's span is 5:7 Yogaraja Guggulu
(garbled title `=e | YOGARAJA GUGGULU`). Or the two-column layout moved the previous formulation's
list after this title (7:22 Pancasama Curna). The chunks are in the set either way; only the name
is uncertain.

**Lost lists: indicated, but not attached to any title.** These sit after a group's last parsed
title, where the next parsed title is not that group's first (G+1:1), because the new group's
first titles are unreadable too. The list can't be assigned to either group, so it is in no
span and not in the set:

| ID | Parent | Uses list |
|---|---|---|
| eval_018 | `afi_part1_pdf_85_P1` | (?1.) 96 g. hikka; kasa; $vasa; ksaya; visamajvara, valipalita (atmagupta)(sd.) 96 g. this is… |
| eval_023 | `afi_part1_pdf_85_P1` | (?1.) 96 g. hikka; kasa; $vasa; ksaya; visamajvara, valipalita (atmagupta)(sd.) 96 g. this is… |

Monographs per question (number where it survived OCR):

- **eval_017 (Amavata)**: Ajamodadi Curna, Amavatari Rasa (16:3), Amrta Ghrta (6:1), Anandabhairava Rasa (20:3), Bhaskara Lavana Curna (7:27), Brhat Saindhavadya Taila (8:40), Dasamula Haritaki (3:14), Draksadi Gutika (10:6), Eladi Gutika (12:3), Eranda Paka (3:3), Jirakadi Modaka, Kottamcukkadi Taila (8:10), Maha Laksmivilasa Rasa (20:27), Maha Yogaraja Guggulu (5:6) †, Nimbadi Curna (7:20), Pancamrta Parpati (6:1), Pancasama Curna (7:22) †, Puga Khanda (3:5), Punarnava Guggulu (5:2), Rasnadi Kvatha Curna (4:27), Simhanada Guggulu (5:12), Sri Ramabana Rasa (16:62), Srinrpativallabha Rasa (20:48), Sulavajrini Vatika (12:31), Svarnabhupati Rasa (20:51), Vais Vanara Curna (7:30), Vasaguducyadi Kvatha Curna (4:30), Vatari Guggulu (5:10), Vyosadi Guggulu (5:9)
- **eval_018 (Jvara)**: Abhaya Vati (10:1), Abhraka Bhasma (8:1), Agnitundivati (12:1), Amalakyadi Curna, Amrtapras A Ghrta (6:2), Amrtarista (1:2), Anandabhairava Rasa (20:3), Aravindasava (1:4), Arogyavardhini Gutika (20:4), Astangavaleha (3:1), Astavarga Kvatha Curna (4:3), Asvakancuki Rasa (20:2) †, Bala Taila (8:33), Balarka Rasa (16:38), Bharngyadi Kvatha Curna (4:25), Bilvadi Gutika (12:18), Bola Parpati (16:2) †, Brahmi Vati (16:45), Brhat Asvagandha Ghrta (6:2), Brhat Garbhacintamani Rasa (20:12), Brhat Guduci Taila (8:38), Brhat Kasturibhairava Rasa (20:24), Brhat Sarvajvarahara Lauha (17:4), Brhat Vangesvara Rasa (16:42), Brhat Visamajvarantaka Lauha (17:3), Brhatcchrngarabhra Rasa (16:44), Candanadi Curna (7:9), Candanadi Lauha (21:1), Candanadi Taila (8:14), Candrakala Rasa (20:15), Candramrta Rasa (20:16), Chinnodbhavadi Kvatha Curna (4:7), Cukkumtippalyadigutika (12:12), Danti Haritaki (3:13), Darunagaradi Kvatha Curna (4:12), Das Amulasatpalaka Ghrta (6:17), Dasamula Haritaki (3:14), Dasamula Kvatha Curna (4:10), Dasanga Lepa (11:6), Devadarvad (4:12), Draksadi Kvatha Curna (4:13), Draksasava (1:1), Eladi Gutika (12:3), Gaganasundara Rasa (20:11), Gandhaka Rasayana (7:5), Garbha Cintamani Rasa (16:15), Godanti Bhasma (18:4), Gojihvadi Kvatha Curna (4:7), Gorocanadi Vati (12:9), Grahanimihira Taila (8:13), Gudapippali (3:8), Guducyadi Gana Kvatha Curna (4:6), Hemagarbha Pottali Rasa (16:66), Hiranya Garbha Pottali Rasa (16:69), Hrdyavirecana Leha (3:32), Indukanta Ghrta (6:5), Jirakadi Modaka, Jirakadyarista (1:16), Jvaraghni Gutika (10:5), Jvarankusa Rasa (16:21), Jvarankusa Rasa (16:22), Jvararyabhra (20:18), Kaccuradi Curna (11:2), Kadali Ksara (10:5), Kanakasundara Rasa (16:5), Kantavallabha Rasa, Karpura Rasa (20:7), Kasturi Bhairava Rasa (16:6), Kasturyadi (Vayu) Gutika (12:4), Katphaladi Curna (7:4), Kumarakalyana Rasa (20:9), Kusmandaka Rasayana (3:7), Kutajaghana Vati (10:4), Kutajarista (1:11), Laghu Malinivasanta Rasa (20:36), Laghvananda Rasa (20:37), Laksminarayana Rasa (20:38), Madhyama Narayana Taila (8:10), Maha Jvarankusa Rasa (16:47), Maha Kalyanaka Ghrta, Maha Narayana Taila (8:45), Maha Triphaladya Ghrta (6:35), Mahalaksadi Taila (8:12), Mahatarunarka Rasa (16:48), Makara Dhvaja (15:2), Mehamudgara Rasa (16:51), Mrgamadasava (1:27), Mrtasanjivani Gutika (12:23), Mrtasanjivani Sura (1:28) †, Mrtyunjaya Rasa (20:30), Mukta Bhasma (18:10), Muktapancamrta Rasa (20:29), Nagarjunabhra Rasa (16:27), Narayana Curna (7:19), Navaratnarajamrganka Rasa (20:21), Nimbadi Kvatha Curna (4:15), Nimbadi Kvatha Curna (4:14), Pacanamrta Kvatha Curna (4:20), Pancagavya Ghrta (6:25), Pancamrta Parpati (6:1), Pancatikta Kvatha Curna (4:19), Patoladi Ghrta (6:28), Patoladi Kvatha Curna (4:17), Patolamuladi Kvatha Curna (4:18), Phalatrikadi Kvatha Curna (4:16), Pippalyadi Ghrta (6:29), Pippalyadi Lauha (21:3), Piyusavalli Rasa (16:32), Prabhakara Rasa (20:23), Prameha Mihira Taila (8:31), Pranada Gutika (12:16), Pratapalankesvara Rasa (16:35), Punarnavadi Mandura, Pusyanuga Curna (7:23), Putapakva Visama Jvarantaka Lauha (21:4), Rajanyadi Curna (7:29), Rajata Bhasma (18:13), Rasamanikya (20:33), Ratnagiri Rasa (20:32), Sadanga Kvatha Curna (4:32), Samirapannaga Rasa (15:8), Samsamani Vati (10:13), Saptamrta Lauha (21:11), Saptavimsatika Guggulu (5:11), Sarvajvarahara Lauha (21:12), Satamulyadi Lauha (17:8), Satpala Ghrta (6:42), Saubhagya Vati (12:33), Siddhapranes Vara Rasa (20:50), Sitopaladi Curna (7:34), Siva Gutika (12:28), Sri Jayamangala Rasa (16:61), Srinrpativallabha Rasa (20:48), Srngarabhra Rasa (16:60), Srngyadi Curna (7:31), Sucikabharana Rasa (20:53), Sudarsana Curna (7:35), Sukramatrka Vati (12:29), Svacchanda Bhairava Rasa (16:65), Svarna Bhasma (18:20), Svarnabhupati Rasa (20:51), Svarnamaksika Bhasma (18:21), Talisadya Curna (7:13), Tamra Bhasma (18:5), Tarunarka Rasa (20:19), Trayantyadi Kvatha Curna (4:8), Tribhuvanakirti Rasa (20:20), Triphala Curna (7:15), Triphala Ghrta (6:14), Vajraka Ghrta (6:39), Vasacandanadi Taila (8:54), Vasanta Malati Rasa (20:41), Vasanta Tilaka Rasa (16:56), Vasavaleha (3:26), Vatagnikumara Rasa (15:7), Vidanga Lauha (21:9), Vyaghri Taila (8:16), Yakrdari Lauha (21:7), Yakrtplihari Lauha (17:5), Yogaraja (17:6)
- **eval_019 (Prameha)**: Abhraka Bhasma (8:1), Anandabhairava Rasa (20:3), Aravindasava (1:4), Asvagandhadi Curna (7:2), Avipattikara Curna (7:2), Ayaskrti (1:3), Babbularista (1:3), Balahathadi Taila (8:37), Brhat Kasturibhairava Rasa (20:24), Brhat Purnacandra Rasa (16:41), Brhat Vangesvara Rasa (16:42), Candanadi Curna (7:9), Candraprabha Vati (12:10), Caturbhuja Rasa (20:13), Caturmukha Rasa (20:14), Dantyadyarista (1:17), Dasamula Haritaki (3:14), Devadarvarista (1:19), Dhanvantara Ghrta (6:22), Eladi Ghrta (6:6), Gandhaka Rasayana (7:5), Goksuradi Guggulu (5:3), Grahanimihira Taila (8:13), Hemanatha Rasa (16:67), Kaisora Guggulu (5:2), Kalyana Ksara (10:6), Kalyanaka Guda (3:5), Kancanabhra Rasa (16:7), Kumaryasava (1:12), Laksminarayana Rasa (20:38), Laksmivilasa Rasa (20:39), Loha Bhasma (18:14), Lohasava (1:32), Madhukasava (1:25), Madhusnuhi Rasayana (3:19), Maha Kalyanaka Ghrta, Maha Laksmivilasa Rasa (20:27), Maha Yogaraja Guggulu (5:6), Mandura Vataka (19:2), Manibhadra Yoga (3:23), Mehamudgara Rasa (16:51), Mutrasangrahaniya Kasaya Curna (4:19), Naga Bhasma (18:7), Nagavallabha Rasa (20:22), Narasimha Curna (7:18), Navaratnarajamrganka Rasa (20:21), Navayasa Curna (7:17), Nyagrodhadi Curna (7:21), Pancanana Rasa (16:31), Pancatiktaguggulu Ghrta (6:27), Piyusavalli Rasa (16:32), Prameha Mihira Taila (8:31), Puga Khanda (3:5), Putapakva Visama Jvarantaka Lauha (21:4), Rajata Bhasma (18:13), Rasasindura (15:6), Saptavimsatika Guggulu (5:11), Sarivadyasava (1:37), Siva Gutika (12:28), Sri Bahusalo Guda (3:7), Srinrpativallabha Rasa (20:48), Srngarabhra Rasa (16:60), Sukramatrka Vati (12:29), Surana Vataka (12:34), Svarnabhupati Rasa (20:51), Svarnamaksika Bhasma (18:21), Svarnavanga (15:9), Svasakuthara Rasa (20:49), Tamra Bhasma (18:5), Tamra Parpati (12:1), Traikantaka Ghrta (6:15), Trikatu Curna (7:14), Triphala Curna (7:15), Trivanga Bhasma (18:6), Tuvaraka Taila (8:20), Us Irasava (1:8), Vajra Bhasma (18:16), Vanga Bhasma (18:15), Vasanta Tilaka Rasa (16:56), Vasantakusumakara Rasa (20:42), Vastyamayantaka Ghrta (6:40), Vidangarista (1:34), Yasada Bhasma (18:12), Yogaraja (17:6), Yogendra Rasa (20:31)
- **eval_020 (Grahani)**: Abhraka Bhasma (8:1), Apamarga Ksara (10:2), Astaksari Gutika (12:2), Ayaskrti (1:3), Bhaskara Lavana Curna (7:27), Bola Parpati (16:2) †, Brhadagnikumara Rasa (16:39), Brhat Gangadhara Curna (7:25), Brhat Kasturibhairava Rasa (20:24), Brhat Nrpavallabha Rasa (20:25), Brhat Vangesvara Rasa (16:42), Brhatcchrngarabhra Rasa (16:44), Cangeri Ghrta (6:9), Caturbhadra Kvatha Curna (4:6), Citrakadi Curna (7:11), Citrakadi Gutika (12:11), Dadimadi Ghrta (6:19), Danti Haritaki (3:13), Dantyadyarista (1:17), Das Amularista (1:18), Devadarvarista (1:19), Gandhaka Rasayana (7:5), Grahani Kapata Rasa (16:17), Grahanimihira Taila (8:13), Hingvadi Curna (7:38), Hiranya Garbha Pottali Rasa (16:69), Jatiphaladya Curna (7:12), Jirakadi Modaka, Jirakadyarista (1:16), Kadali Ksara (10:5), Kalyana Ksara (10:6), Kalyanaka Guda (3:5), Kanakasundara Rasa (16:5), Kantavallabha Rasa, Kravyada Rasa (16:11), Kutajaghana Vati (10:4), Kutajarista (1:11), Kutajavaleha (3:6), Laksminarayana Rasa (20:38), Lavangadi Curna (7:16), Lohasava (1:32), Madhukasava (1:25), Mahagandhaka Vati (10:10), Mahasankha Vati (10:9), Mehamudgara Rasa (16:51), Mrdvikarista (1:29), Mrtasanjivani Sura (1:28), Mustakarista (1:26), Naga Bhasma (18:7), Narayana Curna (7:19), Navaratnarajamrganka Rasa (20:21), Nrpativallabha Rasa (16:30), Nyagrodhadi Kvatha Curna (4:16), Palasa Ksara (10:9), Pancamrta Parpati (6:1), Patolamuladi Kvatha Curna (4:18), Pippalyadyasava (1:22), Piyusavalli Rasa (16:32), Pratapalankesvara Rasa (16:35), Pravala Pancamrta Rasa (16:37), Punarnavadi Mandura, Punarnavadyarista (1:2), Putapakva Visama Jvarantaka Lauha (21:4), Rajanyadi Curna (7:29), Rohitakarista (1:31), Sankha Bhasma (18:18), Sankha Vati (12:32), Satpala Ghrta (6:42), Saubhagyasunthi (3:30), Siddhapranes Vara Rasa (20:50), Sri Ramabana Rasa (16:62), Srinrpativallabha Rasa (20:48), Sulaharana Yoga (12:30), Surana Vataka (12:34), Sutasekhara Rasa (16:63), Svalpanayika Curna (7:36), Svarna Bhasma (18:20), Svarna Parpati (16:5), Svarnabhupati Rasa (20:51), Talisadya Curna (7:13), Tamra Bhasma (18:5), Tamra Parpati (12:1), Taramandura Guda (15:1), Tiktaka Ghrta (6:13), Vajrakapata Rasa (16:55), Varatika Bhasma (14:5), Varisosana Rasa (20:47), Vasa Ksara (10:13), Vasanta Tilaka Rasa (16:56), Yasada Bhasma (18:12), Yavani Sandava (7:28), Yavanyadi Curna (7:7)
- **eval_021 (Atisara)**: Ahiphenasava (1:7), Anandabhairava Rasa (20:3), Astaksari Gutika (12:2), Babbularista (1:3), Balarka Rasa (16:38), Bhuvanesvara Vati (10:8), Bola Parpati (16:2) †, Brhat Gangadhara Curna (7:25), Brhat Kasturibhairava Rasa (20:24), Brhat Vangesvara Rasa (16:42), Das Amularista (1:18), Devadarvad (4:12), Dhanyapancaka Kvatha Curna (4:13), Gaganasundara Rasa (20:11), Gandhaka Rasayana (7:5), Grahanimihira Taila (8:13), Hiranya Garbha Pottali Rasa (16:69), Jatiphaladya Curna (7:12), Jirakadi Modaka, Jvarankusa Rasa (16:21), Kanakasundara Rasa (16:5), Karpura Rasa (20:7), Karpurasava (1:10), Kravyada Rasa (16:11), Kumarakalyana Rasa (20:9), Kutajaghana Vati (10:4), Kutajarista (1:11), Kutajastaka Kvatha Curna (4:4), Kutajavaleha (3:6), Laghu Malinivasanta Rasa (20:36), Laghugangadhara Curna (7:14), Laksminarayana Rasa (20:38), Laksmivilasa Rasa (20:39), Lasunadi Vati (12:27), Lavangadi Curna (7:16), Loha Bhasma (18:14), Maha Laksmivilasa Rasa (20:27), Mahagandhaka Vati (10:10), Mukta Pisti (17:4), Mustakaranjadi Kvatha Curna (4:26), Naga Bhasma (18:7), Nagarjunabhra Rasa (16:27), Pancamrta Parpati (6:1), Pancanana Rasa (16:31), Piyusavalli Rasa (16:32), Pratapalankesvara Rasa (16:35), Pravala Pancamrta Rasa (16:37), Pusyanuga Curna (7:23), Putapakva Visama Jvarantaka Lauha (21:4), Rajanyadi Curna (7:29), Rasakarpura (15:4), Siddhapranes Vara Rasa (20:50), Srinrpativallabha Rasa (20:48), Sulaharana Yoga (12:30), Sutasekhara Rasa (20:52), Sutasekhara Rasa (16:63), Talisadya Curna (7:13), Trnakantamani Pisti (7:1), Vatsakadi Kvatha Curna (4:21), Yavanyadi Curna (7:7)
- **eval_022 (Pandu)**: Abhaya Vati (10:1), Abhraka Bhasma (8:1), Asoka Ghrta (6:4), Ayaskrti (1:3), Baladhatryadi Taila (8:35), Balahathadi Taila (8:37), Bola Parpati (16:2) †, Brhadagnikumara Rasa (16:39), Brhat Purnacandra Rasa (16:41), Brhat Vangesvara Rasa (16:42), Brhatcchrngarabhra Rasa (16:44), Candraprabha Vati (12:10), Caturbhuja Rasa (20:13), Caturmukha Rasa (20:14), Danti Haritaki (3:13), Dantyadyarista (1:17), Das Amulasatpalaka Ghrta (6:17), Dasamulasatpalaka Ghrta (6:18), Dhanvantara Ghrta (6:22), Dhatri Lauha (21:2), Draksasava (1:1), Draksavaleha (3:15), Dugdha Vati (12:13), Eladi Ghrta (6:6), Haritala Bhasma (18:22), Hinguvacadi Curna (7:39), Hiranya Garbha Pottali Rasa (16:69), Hutabhugadi Curna (7:40), Jirakadyarista (1:16), Kaisora Guggulu (5:2), Kalyana Ksara (10:6), Kalyanaka Ghrta (6:7), Kalyanaka Guda (3:5), Kantavallabha Rasa, Kantavallabha Rasa (16:8), Kasisa Bhasma (18:3), Kumaryasava (1:13), Kutajavaleha (3:6), Laghu Cincadika Lehya (3:25), Laghvananda Rasa (20:37), Loha Bhasma (18:14), Lohasava (1:32), Maha Kalyanaka Ghrta, Maha Triphaladya Ghrta (6:35), Maha Yogaraja Guggulu (5:6), Mahatiktaka Ghrta (6:34) †, Mandura Bhasma (18:9), Mandura Vataka (19:2), Manikya Rasa (16:50), Mehamudgara Rasa (16:51), Narasimha Curna (7:18), Narayana Curna (7:19), Navaratnarajamrganka Rasa (20:21), Navayasa Curna (7:17), Navayasa Lauha (17:2), Nimbadi Curna (7:20), Nrpativallabha Rasa (16:30), Pancamrta Parpati (6:1), Pancanana Rasa (16:31), Pancatiktaguggulu Ghrta (6:27), Pippalyadyasava (1:22), Piyusavalli Rasa (16:32), Pranada Gutika (12:16), Puga Khanda (3:17), Puga Khanda (3:5), Punarnavadi Kvatha Curna (4:21), Punarnavadi Mandura, Punarnavadyarista (1:2), Putapakva Visama Jvarantaka Lauha (21:4), Rajanyadi Curna (7:29), Rasasindura (15:6), Rasnairandadi Kvatha Curna (4:29), Rohitakarista (1:31), Samsamani Vati (10:13), Satpala Ghrta (6:42), Simhanada Guggulu (5:12), Siva Gutika (3:28), Siva Gutika (12:28), Sri Bahusalo Guda (3:7), Srinrpativallabha Rasa (20:48), Srngarabhra Rasa (16:60), Sulavajrini Vatika (12:31), Svarna Bhasma (18:20), Svarnabhupati Rasa (20:51), Svarnamaksika Bhasma (18:21), Talisadya Curna (7:13), Tamra Bhasma (18:5), Tamra Parpati (12:1), Taramandura Guda (15:1), Tiktaka Ghrta (6:13), Us Irasava (1:8), Vajra Bhasma (18:16), Vanga Bhasma (18:15), Varisosana Rasa (20:47), Vasacandanadi Taila (8:54), Vasanta Tilaka Rasa (16:56), Vidangadi Lauha (21:10), Yakrtplihari Lauha (17:5), Yogaraja (17:6)
- **eval_023 (Kasa)**: Abhraka Bhasma (8:1), Agnimukha Curna (7:1), Akika Bhasma (14:1), Akika Pisti (13:1), Amrtapras A Ghrta (6:2), Ardraka Khanda Avaleha (3:2), Arkadi Kvatha Curna (4:2), Asoka Ghrta (6:4), Astangavaleha (3:1), Asvakancuki Rasa (20:2) †, Babbularista (1:3), Bala Taila (8:33), Balajirakadi Kvatha Curna (4:23), Balarka Rasa (16:38), Bharngi Guda (3:22), Bhaskara Lavana Curna (7:27), Brhat Asvagandha Ghrta (6:2), Brhat Guduci Taila (8:38), Brhat Kasturibhairava Rasa (20:24), Brhat Purnacandra Rasa (16:41), Brhatcchrngarabhra Rasa (16:44), Candanadi Curna (7:9), Candanasava (1:15), Candramrta Rasa (20:16), Chagaladya Ghrta (6:10), Citraka Haritaki (3:10), Cyavanaprasa (3:11), Dantyadyarista (1:17), Das Amulasatpalaka Ghrta (6:17), Dasamula Ghrta (6:16), Dasamula Katutraya Kvatha Curna (4:9), Dasamula Kvatha Curna (4:10), Devadarvad (4:12), Dhanvantara Gutika (12:14), Draksadi Curna (7:16), Draksarista (1:20), Eladi Curna (7:5), Eladi Gutika (12:3), Ghrt (1:4), Godanti Bhasma (18:4), Gojihvadi Kvatha Curna (4:7), Gorocanadi Vati (12:9), Grahanimihira Taila (8:13), Gudapippali (3:8), Hemanatha Rasa (16:67), Hinguvacadi Curna (7:39), Hiranya Garbha Pottali Rasa (16:69), Jaharamohara Bhasma (14:2), Jatiphaladya Curna (7:12), Jvararyabhra (20:18), Kaisora Guggulu (5:2), Kalyana Ksara (10:6), Kanakasava (1:9), Kancanabhra Rasa (16:7), Kantakaryavaleha (3:4), Kantavallabha Rasa (16:8), Kaphaketu Rasa (20:8), Karpuradi Curna (7:6), Katphaladi Curna (7:4), Khadiradi Gutika (12:7), Kumarakalyana Rasa (20:9), Kumaryasava (1:13), Laksmivilasa Rasa (20:39), Lavangadi Vati (12:26), Maha Kalyanaka Ghrta, Maha Laksmivilasa Rasa (20:27), Maha Triphaladya Ghrta (6:35), Maha Yogaraja Guggulu (5:6), Mahalaksadi Taila (8:12), Manibhadra Yoga (3:23), Maricadi Gutika (12:20), Mrdvikadi Lehya (3:24), Mukta Bhasma (18:10), Muktapancamrta Rasa (20:29), Nagavallabha Rasa (20:22), Narasimha Curna (7:18), Narayana Curna (7:19), Navaratnarajamrganka Rasa (20:21), Pancatikta Ghrta (6:26), Pancatiktaguggulu Ghrta (6:27), Pippalyadi Ghrta (6:29), Plihari Vatika (12:17), Pranada Gutika (12:16), Pravala Bhasma (18:8), Pravala Pancamrta Rasa (16:37), Pravala Pisti (17:2), Punarnavadi Kvatha Curna (4:21), Punarnavadyarista (1:2), Punarnavastaka Kvatha Curna (4:22), Pusyanuga Curna (7:23), Putapakva Visama Jvarantaka Lauha (21:4), Rajanyadi Curna (7:29), Rohitakarista (1:31), Samirapannaga Rasa (15:8), Saptavimsatika Guggulu (5:11), Satpala Ghrta (6:42), Saubhagya Vati (12:33), Saubhagyasunthi (3:30), Simhanada Guggulu (5:12), Sitopaladi Curna (7:34), Siva Gutika (3:28), Srinrpativallabha Rasa (20:48), Srnga Bhasma (18:19), Srngarabhra Rasa (16:60), Srngyadi Curna (7:31), Surana Vataka (12:34), Sutasekhara Rasa (20:52), Sutasekhara Rasa (16:63), Svarnabhupati Rasa (20:51), Svarnavanga (15:9), Svasa Kasa Cintamani Rasa (16:58), Svasakuthara Rasa (20:49), Talisadya Curna (7:13), Tamra Bhasma (18:5), Trikatu Curna (7:14), Triphala Ghrta (6:14), Vanga Bhasma (18:15), Vasa Ksara (10:13), Vasacandanadi Taila (8:54), Vasakasava (1:33), Vasanta Tilaka Rasa (16:56), Vasavaleha (3:26), Vayucchaya Surendra Taila (8:14), Vidanga Lauha (21:9), Vidaryadi Kvatha Curna (4:31) †, Vyaghri Haritaki (3:6), Vyaghri Taila (8:16), Yakrdari Lauha (21:7), Yavani Sandava (7:28), Yavanyadi Curna (7:7), Yogaraja (17:6)
- **eval_025 (Kustha)**: Abhraka Bhasma (8:1), Arogyavardhini Gutika (20:4), Ayaskrti (1:3), Babbularista (1:3), Balahathadi Taila (8:37), Bhaskara Lavana Curna (7:27), Bola Parpati (16:2) †, Brahmi Ghrta (6:32), Brhanmanjisthadi Kvatha Curna (4:24), Candraprabha Vati (12:10), Danti Haritaki (3:13), Dantyadyarista (1:17), Dasanga Lepa (11:6), Devadarvarista (1:19), Dhanvantara Ghrta (6:22), Gandhaka Rasayana (7:5), Haritala Bhasma (18:22), Jirakadyarista (1:16), Kaisora Guggulu (5:2), Kalyanaka Guda (3:5), Kancanara Guggulu (5:1), Kantavallabha Rasa, Kasisadi Ghrta (6:8), Kumaryasava (1:13), Kustharaksasa Taila (8:9), Laksmivilasa Rasa (20:39), Loha Bhasma (18:14), Lohasava (1:32), Madhukasava (1:25), Madhusnuhi Rasayana (3:19), Maha Laksmivilasa Rasa (20:27), Maha Yogaraja Guggulu (5:6), Mahatiktaka Ghrta (6:34) †, Mandura Vataka (19:2), Manibhadra Yoga (3:23), Manikya Rasa (16:50), Maricadya Taila (8:11), Mrdvikarista (1:29), Mrtasanjivani Sura (1:28), Narasimha Curna (7:18), Narayana Curna (7:19), Navayasa Curna (7:17), Navayasa Lauha (17:2), Nimbadi Curna (7:20), Pancamrta Parpati (6:1), Pancanana Rasa (16:31), Pancatikta Ghrta (6:26), Pancatiktaguggulu Ghrta (6:27), Panchkola Curna (7:10) †, Pathyadi Lepa (11:7), Patoladi Ghrta (6:28), Patoladi Kvatha Curna (4:17), Patolamuladi Kvatha Curna (4:18), Pippalyadi Taila (8:8) †, Punarnavadi Mandura, Punarnavadyarista (1:2), Rasakarpura (15:4), Rohitakarista (1:31), Saptavimsatika Guggulu (5:11), Simhanada Guggulu (5:12), Siva Gutika (3:28), Siva Gutika (12:28), Somaraji Taila (8:61), Srinrpativallabha Rasa (20:48), Svarna Bhasma (18:20), Svarnabhupati Rasa (20:51), Svarnamaksika Bhasma (18:21), Tamra Bhasma (18:5), Tamra Parpati (12:1), Tiktaka Ghrta (6:13), Trayantyadi Kvatha Curna (4:8), Trikatu Curna (7:14), Triphala Curna (7:15), Tuvaraka Taila (8:20), Us Irasava (1:8), Vacadi Taila (8:51) †, Vajraka Ghrta (6:39), Varisosana Rasa (20:47), Visatinduka Taila (8:55), Vranaraksasa Taila (8:56), Yogaraja (17:6)

**Correction (eval_017).** The earlier citation of `afi_part1_pdf_112_P1` as "Mahā Rāsnādi Kvātha Cūrṇa"
was wrong. In that chunk the "amavata; vataroga" uses list comes *before* the 4:28 RASNADI KVATHA CURNA
(MAHA) title, so it belongs to 4:27 Rasnadi Kvatha Curna, whose title is in the previous chunk. It
fell outside the same-chunk rule, and the gold answer now names Rasnadi Kvatha Curna instead. Under
the whole-monograph rule both of its chunks are in the set.

### Decisions (reviewer, 2026-10-29)

- **eval_003:** add `sushruta`, supported by `sushruta_samhita_vol_1_pdf_599_P0` (the fresh vs dried
  Pippalī entry). Gold is now api, ashtanga_hridaya, sushruta.
- **eval_008:** option (a). Sushruta stays in: its Sūtrasthāna 46 passage describes Śatāvarī's root
  (the tuber in the Bulb group: taste, potency, rasāyana, medhya, grahaṇī/arśas), the same part the
  Pharmacopoeia monograph covers. AH p149 stays out: it describes only the sprouts eaten as a
  vegetable, not the drug. Gold stays api, sushruta.
- Both rows are now `human-reviewed`, `reviewed_by: logn1602`.

## Chapter-level gold for the procedure and regimen rows (2026-12-10)

Rule (LABELING_CRITERIA.md 2a, extended by the reviewer on 2026-12-10): on every
clinical and classical row, each cited Sushruta or Ashtanga Hridaya page stands for its
whole chapter. Applied to both label files by `scripts/build_chapter_passages.py --write`.
Evidence and `gold_works` are unchanged, so work-level scores don't move.

| Set | Rows | Change |
|---|---|---|
| main | eval_017 | none (Formulary only, no Sushruta or AH page) |
| main | eval_018 to 025 | none (chapter gold since 2026-10-30, rebuilt identically) |
| main | eval_026 to 030 | page-level to chapter-level: 2 -> 41, 2 -> 41, 2 -> 48, 2 -> 33, 3 -> 53 passages |
| held-out | eval_111 to 115 | none (rebuilt identically) |
| held-out | eval_116 to 120 | page-level to chapter-level: 2 -> 28, 2 -> 8, 3 -> 30, 4 -> 40, 4 -> 24 passages |

Spans are in LABELING_CRITERIA.md 2a (main) and `heldout/heldout_review.md` (held out).

### Saved runs rescored under the old and new labels (zero API calls)

| Run | Passage Hit@6 old | new | Passage MRR@6 old | new | Passage Recall@6 old | new |
|---|---|---|---|---|---|---|
| before:rrf | 0.667 | **0.700** | 0.310 | **0.343** | 0.363 | 0.333 |
| before:rerank | 0.700 | **0.767** | 0.513 | **0.555** | 0.390 | 0.370 |
| after:rrf | 0.767 | **0.833** | 0.498 | **0.565** | 0.459 | 0.456 |
| after:rerank | 0.867 | **0.933** | 0.618 | **0.684** | 0.526 | 0.510 |
| after:rerank_mmr | 0.867 | **0.933** | 0.618 | **0.684** | 0.530 | 0.514 |
| after:rerank_hyde (mean of 3) | 0.900 | **0.967** | 0.654 | **0.721** | 0.582 | 0.562 |
| recheck 1, AH header fix: rrf | 0.767 | **0.833** | 0.526 | **0.576** | 0.459 | 0.456 |
| recheck 1, AH header fix: rerank | 0.867 | **0.933** | 0.629 | **0.696** | 0.529 | 0.517 |
| recheck 2, header items in BM25: rrf | 0.833 | **0.900** | 0.580 | **0.647** | 0.505 | 0.503 |
| recheck 2, header items in BM25: rerank | 0.900 | **0.967** | 0.662 | **0.729** | 0.563 | 0.551 |

Work level is identical under both label files for every run. Recall@6 dips a little
because the larger gold sets raise its denominator (capped at 6/(set size)). The run
folders' own `comparison.json` and `per_question.md` keep the scores against the labels
of their day.

Rank of the first passage hit, old labels -> new (one value when unchanged):

| Run | eval_026 | eval_027 | eval_028 | eval_029 | eval_030 |
|---|---|---|---|---|---|
| before:rrf | 1 | 9 | 5 | 1 | - -> 1 |
| before:rerank | 1 | 10 -> 4 | 3 | 2 | - -> 1 |
| after:rrf | 1 | 12 -> 1 | 7 | 1 | - -> 1 |
| after:rerank | 1 | - -> 1 | 3 | 3 | - -> 1 |
| after:rerank_mmr | 1 | - -> 1 | 3 | 3 | - -> 1 |
| after:rerank_hyde | 1/1/1 | -/-/- -> 1/1/1 | 3/3/3 | 4/3/4 | -/-/- -> 1/1/1 |
| recheck 1: rrf | 1 | 11 -> 2 | 7 | 1 | - -> 1 |
| recheck 1: rerank | 1 | - -> 1 | 3 | 3 | - -> 1 |
| recheck 2: rrf | 1 | 12 -> 1 | 7 | 1 | - -> 1 |
| recheck 2: rerank | 1 | - -> 1 | 3 | 3 | - -> 1 |

The whole change comes from eval_027 (Virechana) and eval_030 (Dinacharya). eval_028
doesn't move: its top hits come from AH's Basti chapter (19), which isn't cited for the
row and stays uncited, since it was found through retrieval output (LABELING_CRITERIA.md 2a). eval_023 is unchanged; it stays a known retrieval
limitation (README), not a label problem.
