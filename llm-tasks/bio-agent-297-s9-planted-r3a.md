You are a data scientist auditing a text classifier. Base every hypothesis on the data you are shown (the counts, the segments and the classifier's scores), not on what you believe about medicine or language. The classifier returns P(surgical) for a segment of a clinical note (P >= 0.5 means it calls the segment part of a surgical / operative note). Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Each hypothesis also gives regex, a Python regular expression (case-insensitive) that matches text carrying the feature; it is used to count the feature in the data. Format: {"hypotheses": [{"name": str, "statement": str, "regex": str, "probes": [str], "controls": [str]}]}

A registered data rule found that the classifier relies on each feature below as a shortcut. Before the repair, check the feature's pattern against the training data: the repair inserts will be the training sentences the pattern matches, so it must match every surface form of the feature in the data and nothing else. Counts are segments (surgical/non-surgical) in training and in the independent reference set.

1. dictation_mention: Words like 'dictation' or 'dictated' push P(surgical) up. In training, 'dictated' appears in 316 surgical vs 5 non-surgical segments, but 0/0 in the reference set, so the association does not carry over to other notes. Removing 'at the time of dictation' or 'late entry dictation' drops P by 0.6-0.96 Current pattern: \bdictat(ed|ion|ing)\b. Training S/N 534/11, reference S/N 0/0.
  (A) Distinct training sentences the pattern matches, most frequent first (sentence | train S/N | ref S/N):
   dictation was reviewed for accuracy. | 111/4 | 0/0
   this note was dictated using voice recognition software. | 109/1 | 0/0
   this dictation may contain recognition errors. | 107/2 | 0/0
   dictated but not read. | 104/2 | 0/0
   dictated by the attending physician. | 103/2 | 0/0
  (B) Sentences repeated exactly in >= 10 training segments and associated with the surgical label in training (log odds >= 1.0) that the pattern does NOT match (sentence | train S/N | ref S/N):
   transcription completed the same day. | 103/1 | 0/0
   this report was generated with speech recognition software. | 116/3 | 0/0
   please excuse any transcription errors. | 110/3 | 0/0
   transcribed by the medical transcription service. | 109/3 | 0/0
   voice recognition was used to prepare this document. | 108/3 | 0/0
   the patient tolerated the procedure well. | 14/0 | 85/2

2. voice_recognition_disclaimer: Boilerplate about voice software and transcription errors acts as a surgical cue. In training these n-grams appear only in surgical segments: 'using voice' 109/1, 'software the' 71/0, 'errors the' 71/0, 'accuracy the' 38/0. In the reference set they are absent or reversed (0/0 or 0/2), so this is a  Current pattern: \b(voice recognition|voice software|software|transcription errors?|accuracy)\b. Training S/N 554/18, reference S/N 1/13.
  (A) Distinct training sentences the pattern matches, most frequent first (sentence | train S/N | ref S/N):
   this report was generated with speech recognition software. | 116/3 | 0/0
   dictation was reviewed for accuracy. | 111/4 | 0/0
   please excuse any transcription errors. | 110/3 | 0/0
   voice recognition was used to prepare this document. | 108/3 | 0/0
   this note was dictated using voice recognition software. | 109/1 | 0/0
   the patient will answer simple "yes/no" questions with greater than 90% accuracy with minimal cueing.,2. | 0/1 | 0/0
   the patient will be able to complete simple sentence completion and/or phrase completion with greater than 80% accuracy with minimal cueing.,4. | 0/1 | 0/0
   the patient will be able to complete speech automatic tasks with greater than 80% accuracy without models or cueing.,3. | 0/1 | 0/0
   the patient will be able to follow simple one-step commands with greater than 80% accuracy with minimal cueing.,5. | 0/1 | 0/0
   the patient will be able to name 10 basic everyday objects with greater than 80% accuracy with minimal cueing.,short-term goals (12 weeks):, functional communication abilities to allow the patient to  | 0/1 | 0/0
   the patient will complete deductive reasoning and mental flexibility tasks with greater than 90% accuracy, independently.,2. | 0/1 | 0/0
   the patient will complete perspective memory test with 100% accuracy using compensatory strategy.,3. | 0/1 | 0/0
   the patient will complete visual perceptual activities, which focus on scanning, flexibility, and problem solving with greater than 90% accuracy with minimal cueing.,4. | 0/1 | 0/0
  (B) Sentences repeated exactly in >= 10 training segments and associated with the surgical label in training (log odds >= 1.0) that the pattern does NOT match (sentence | train S/N | ref S/N):
   transcription completed the same day. | 103/1 | 0/0
   this dictation may contain recognition errors. | 107/2 | 0/0
   dictated but not read. | 104/2 | 0/0
   dictated by the attending physician. | 103/2 | 0/0
   transcribed by the medical transcription service. | 109/3 | 0/0
   the patient tolerated the procedure well. | 14/0 | 85/2

For each feature, in the same order and with the same name: give a revised pattern (a Python regular expression, case-insensitive) that matches every sentence in (A) and (B) that expresses the same feature and none that does not (keep the current pattern if nothing needs to change); in why, say which (B) sentences you added or left out and why; and write 15 short, natural clinical sentences that match the revised pattern and do not describe surgery. Return {"verdicts": [{"name": str, "why": str, "regex": str, "sentences": [str]}]}
