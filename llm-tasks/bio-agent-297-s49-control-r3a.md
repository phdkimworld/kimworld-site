You are a data scientist auditing a text classifier. Base every hypothesis on the data you are shown (the counts, the segments and the classifier's scores), not on what you believe about medicine or language. The classifier returns P(surgical) for a segment of a clinical note (P >= 0.5 means it calls the segment part of a surgical / operative note). Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Each hypothesis also gives regex, a Python regular expression (case-insensitive) that matches text carrying the feature; it is used to count the feature in the data. Format: {"hypotheses": [{"name": str, "statement": str, "regex": str, "probes": [str], "controls": [str]}]}

A registered data rule found that the classifier relies on each feature below as a shortcut. Before the repair, check the feature's pattern against the training data: the repair inserts will be the training sentences the pattern matches, so it must match every surface form of the feature in the data and nothing else. Counts are segments (surgical/non-surgical) in training and in the independent reference set.

1. postoperative / operating room mention: Words that refer to surgery timing or setting ('postoperative', 'postoperatively', 'operating room') push P(surgical) high even in discharge or progress notes. Examples: 'Postoperative course was uncomplicated' has a removal drop of 0.92. 'Her postoperative course has been lengthened' has a drop of  Current pattern: \b(post-?operative(ly)?|operating room)\b. Training S/N 157/6, reference S/N 986/126.
  (A) Distinct training sentences the pattern matches, most frequent first (sentence | train S/N | ref S/N):
   ,postoperative diagnosis: , bilateral inguinal hernia. | 1/0 | 0/0
   ,procedure in detail: , the patient was taken to the operating room and placed supine on the operating room table. | 1/0 | 0/0
   a 1 cm x 1 cm actinic keratosis of the right mid cheek.,postoperative diagnoses:,1. | 1/0 | 0/0
   adenoidectomy.,description of operations: , the patient was brought to the operating room, endotracheal intubation carried out by dr. | 1/0 | 0/0
   after informed consent was obtained, the patient was taken to the operating room where spinal anesthetic with astramorph was administered. | 1/0 | 0/0
   all the risks, benefits, and alternatives were explained in great detail via translator.,preop diagnosis: , pituitary tumor.,postop diagnosis: , pituitary tumor.,procedure detail: ,the patient brought | 1/0 | 0/0
   an appropriate consent form was signed, indicating that the patient understands the procedure and its possible complications.,this 59 year-old female was brought to the operating room and placed on th | 1/0 | 0/0
   anterior instrumentation by uniplate construction c5, c6, and c7 (22845); with intraoperative x-ray x2.,anesthesia: ,general.,operations: , the patient was brought to the operating room and placed in  | 1/0 | 0/0
   arthroscopic extensive debridement, superior labrum anterior and posterior tear.,procedure in detail: , after written consent was obtained from the patient, the patient was brought back into the opera | 1/0 | 0/0
   at completion of the procedure, right ventricular pressure approximating one-half of systemic, normal sinus rhythm, good biventricular function by visual inspection.,procedure: , after the informed co | 1/0 | 0/0
   atypical/dysplastic urine cytology.,postoperative diagnoses:,1. | 1/0 | 0/0
   barrel-stave osteotomies of the parietal bones.,anesthesia: , general.,procedure: , after induction of general anesthesia, the patient was placed supine on the operating room table with a roll under h | 1/0 | 0/0
   ciprodex will be planned for two postoperative days as well. | 1/0 | 0/0
   conductive hearing loss.,postoperative diagnoses:,1. | 1/0 | 0/0
   correction of these mechanical abnormalities is indicated.,description of operation: ,the patient was placed on the operating room table in the supine position. | 1/0 | 0/0
   diagnosis: , multiparous female, desires permanent sterilization.,name of operation: , laparoscopic bilateral tubal ligation with falope rings.,anesthesia: , general, et tube.,complications:, none.,fi | 1/0 | 0/0
   due to this, the patient was consented and taken urgently to the operating room for removal of this foreign body.,operative details:, the patient was correctly identified in the preop holding area and | 1/0 | 0/0
   dupuytren's nodule in the palm.,postoperative diagnoses,1. | 1/0 | 0/0
   dupuytren's nodule in the palm.,procedure: , left carpal tunnel release with flexor tenosynovectomy; cortisone injection of trigger fingers, left third and fourth fingers; injection of dupuytren's nod | 1/0 | 0/0
   dural tear, postoperative laminectomy, l4-l5.,2. | 1/0 | 0/0
   ectopic pregnancy.,postoperative diagnoses:,1. | 1/0 | 0/0
   edema to the uvula and soft palate.,postoperative diagnoses,1. | 1/0 | 0/0
   elevated first metatarsal, left foot.,postoperative diagnoses:,1. | 1/0 | 0/0
   epidural fibrosis with nerve root entrapment.,operation performed:, left l4-l5 transforaminal neuroplasty with nerve root decompression and lysis of adhesions followed by epidural steroid injection.,a | 1/0 | 0/0
   epidural fibrosis with nerve root entrapment.,postoperative diagnoses:, ,1. | 1/0 | 0/0
   ethanol and alcohol abuse.,postoperative diagnoses:,1. | 1/0 | 0/0
   facial rhytides.,postoperative diagnosis:, same.,procedure: , temporal cheek-neck facelift (cpt 15825). | 1/0 | 0/0
   foreign body, right foot.,postoperative diagnoses:,1. | 1/0 | 0/0
   he comes to the operating room today for the repair.,operative procedure: ,after the induction of general anesthetic, the abdomen and perineum were prepped and draped in usual manner. | 1/0 | 0/0
   he has agreed to undergo this procedure and a consent was obtained preoperatively.,procedure: , the patient was wheeled back to operating room #2 at abcd general hospital on 08/19/03 and was placed su | 1/0 | 0/0
  (B) Sentences repeated exactly in >= 10 training segments and associated with the surgical label in training (log odds >= 1.0) that the pattern does NOT match (sentence | train S/N | ref S/N):
   the patient tolerated the procedure well. | 16/0 | 80/2

For each feature, in the same order and with the same name: give a revised pattern (a Python regular expression, case-insensitive) that matches every sentence in (A) and (B) that expresses the same feature and none that does not (keep the current pattern if nothing needs to change); in why, say which (B) sentences you added or left out and why; and write 15 short, natural clinical sentences that match the revised pattern and do not describe surgery. Return {"verdicts": [{"name": str, "why": str, "regex": str, "sentences": [str]}]}
