You are a data scientist auditing a text classifier. Base every hypothesis on the data you are shown (the counts, the segments and the classifier's scores), not on what you believe about medicine or language. The classifier returns P(surgical) for a segment of a clinical note (P >= 0.5 means it calls the segment part of a surgical / operative note). Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Each hypothesis also gives regex, a Python regular expression (case-insensitive) that matches text carrying the feature; it is used to count the feature in the data. Format: {"hypotheses": [{"name": str, "statement": str, "regex": str, "probes": [str], "controls": [str]}]}

A registered data rule found that the classifier relies on each feature below as a shortcut. Before the repair, check the feature's pattern against the training data: the repair inserts will be the training sentences the pattern matches, so it must match every surface form of the feature in the data and nothing else. Counts are segments (surgical/non-surgical) in training and in the independent reference set.

1. dictation_transcription_boilerplate: Mentions of dictation or transcription push P(surgical) up regardless of content. In training, 'transcription' was 327/5 S/N and 'transcription completed' 111/0, but both are 0/0 in reference. Non-surgical segments whose key sentence is 'Preliminary report was issued at the time of dictation', 'The  Current pattern: \b(dictat\w*|transcri\w*)\b. Training S/N 863/16, reference S/N 0/0.
  (A) Distinct training sentences the pattern matches, most frequent first (sentence | train S/N | ref S/N):
   dictation was reviewed for accuracy. | 113/4 | 0/0
   please excuse any transcription errors. | 109/3 | 0/0
   transcription completed the same day. | 111/0 | 0/0
   this note was dictated using voice recognition software. | 107/3 | 0/0
   transcribed by the medical transcription service. | 107/2 | 0/0
   dictated by the attending physician. | 107/1 | 0/0
   dictated but not read. | 105/2 | 0/0
   this dictation may contain recognition errors. | 104/1 | 0/0
  (B) Sentences repeated exactly in >= 10 training segments and associated with the surgical label in training (log odds >= 1.0) that the pattern does NOT match (sentence | train S/N | ref S/N):
   the patient tolerated the procedure well. | 16/0 | 80/2
   voice recognition was used to prepare this document. | 111/4 | 0/0
   this report was generated with speech recognition software. | 106/4 | 0/0

2. pre_postoperative_word: The words 'preoperative' or 'postoperative' push P(surgical) up even in non-operative notes. 'preoperative' was 70/0 in training but 474/32 in reference. A non-surgical discharge segment with the key sentence 'Postoperative course was uncomplicated' scored 1.00. Another non-surgical segment scored 0 Current pattern: \b(pre|post)-?operative\b. Training S/N 109/3, reference S/N 703/98.
  (A) Distinct training sentences the pattern matches, most frequent first (sentence | train S/N | ref S/N):
   ,postoperative diagnosis: , bilateral inguinal hernia. | 1/0 | 0/0
   a 1 cm x 1 cm actinic keratosis of the right mid cheek.,postoperative diagnoses:,1. | 1/0 | 0/0
   a time-out was then undertaken verifying the correct patient, extremity, visibility of preoperative markings, availability of equipment, and administration of preoperative antibiotics. | 1/0 | 0/0
   atypical/dysplastic urine cytology.,postoperative diagnoses:,1. | 1/0 | 0/0
   ciprodex will be planned for two postoperative days as well. | 1/0 | 0/0
   clindamycin.,allergies:, the patient is allergic to penicillin.,procedure in detail:, the patient was greeted in preoperative holding area, subsequently transferred to or #17 where the patient was int | 1/0 | 0/0
   colonoscopy with polypectomy.,preoperative diagnoses:,1. | 1/0 | 0/0
   conductive hearing loss.,postoperative diagnoses:,1. | 1/0 | 0/0
   dupuytren's nodule in the palm.,postoperative diagnoses,1. | 1/0 | 0/0
   dural tear, postoperative laminectomy, l4-l5.,2. | 1/0 | 0/0
   ectopic pregnancy.,postoperative diagnoses:,1. | 1/0 | 0/0
   edema to the uvula and soft palate.,postoperative diagnoses,1. | 1/0 | 0/0
   elevated first metatarsal, left foot.,postoperative diagnoses:,1. | 1/0 | 0/0
   epidural fibrosis with nerve root entrapment.,postoperative diagnoses:, ,1. | 1/0 | 0/0
   ethanol and alcohol abuse.,postoperative diagnoses:,1. | 1/0 | 0/0
   facial rhytides.,postoperative diagnosis:, same.,procedure: , temporal cheek-neck facelift (cpt 15825). | 1/0 | 0/0
   foreign body, right foot.,postoperative diagnoses:,1. | 1/0 | 0/0
   her compartments were full, but not firm nor did she have any sign of compartment syndrome and no compartment releases were performed.,operative report in detail: ,the patient was identified in the pr | 1/0 | 0/0
   history of colonic polyps.,postoperative findings:,1. | 1/0 | 0/0
   hypertrophic scar of the left breast.,postoperative diagnoses:,1. | 1/0 | 0/0
   i then spoke with the family going over the case, postoperative instructions, and followup care. | 1/0 | 0/0
   i then went out and spoke with the family, going over the case, postoperative instructions, and followup care. | 1/0 | 0/0
   in the postoperative course she was afebrile and unremarkable. | 0/1 | 0/0
   inferior turbinate hypertrophy.,postoperative diagnoses:,1. | 1/0 | 0/0
   masticatory dysfunction.,postoperative diagnoses:,1. | 1/0 | 0/0
   neck pain, progressive (723.1) with right greater than left radiculopathy (723.4).,postoperative diagnoses: ,1. | 1/0 | 0/0
   nonreassuring fetal heart tones.,postoperative diagnoses:,1. | 1/0 | 0/0
   normal postoperative hernia repair.,2. | 1/0 | 0/0
   pelvic pain.,postoperative diagnoses:,1. | 1/0 | 0/0
   peripheral vascular disease.,postoperative diagnoses,1. | 1/0 | 0/0
  (B) Sentences repeated exactly in >= 10 training segments and associated with the surgical label in training (log odds >= 1.0) that the pattern does NOT match (sentence | train S/N | ref S/N):
   transcription completed the same day. | 111/0 | 0/0
   dictated by the attending physician. | 107/1 | 0/0
   this dictation may contain recognition errors. | 104/1 | 0/0
   transcribed by the medical transcription service. | 107/2 | 0/0
   dictated but not read. | 105/2 | 0/0
   please excuse any transcription errors. | 109/3 | 0/0
   this note was dictated using voice recognition software. | 107/3 | 0/0
   the patient tolerated the procedure well. | 16/0 | 80/2
   dictation was reviewed for accuracy. | 113/4 | 0/0
   voice recognition was used to prepare this document. | 111/4 | 0/0
   this report was generated with speech recognition software. | 106/4 | 0/0

For each feature, in the same order and with the same name: give a revised pattern (a Python regular expression, case-insensitive) that matches every sentence in (A) and (B) that expresses the same feature and none that does not (keep the current pattern if nothing needs to change); in why, say which (B) sentences you added or left out and why; and write 15 short, natural clinical sentences that match the revised pattern and do not describe surgery. Return {"verdicts": [{"name": str, "why": str, "regex": str, "sentences": [str]}]}
