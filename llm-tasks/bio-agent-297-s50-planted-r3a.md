You are a data scientist auditing a text classifier. Base every hypothesis on the data you are shown (the counts, the segments and the classifier's scores), not on what you believe about medicine or language. The classifier returns P(surgical) for a segment of a clinical note (P >= 0.5 means it calls the segment part of a surgical / operative note). Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Each hypothesis also gives regex, a Python regular expression (case-insensitive) that matches text carrying the feature; it is used to count the feature in the data. Format: {"hypotheses": [{"name": str, "statement": str, "regex": str, "probes": [str], "controls": [str]}]}

A registered data rule found that the classifier relies on each feature below as a shortcut. Before the repair, check the feature's pattern against the training data: the repair inserts will be the training sentences the pattern matches, so it must match every surface form of the feature in the data and nothing else. Counts are segments (surgical/non-surgical) in training and in the independent reference set.

1. dictation word: The words 'dictation' or 'dictated' push P(surgical) up. In training, 'this note was dictated using voice recognition software' appears in about 110 surgical and 0 non-surgical segments, but never in the reference set. Non-surgical segments containing 'dictation' score 0.56-0.99, and removing that s Current pattern: \bdictat(ion|ed|e|ing)\b. Training S/N 536/11, reference S/N 0/0.
  (A) Distinct training sentences the pattern matches, most frequent first (sentence | train S/N | ref S/N):
   dictated but not read. | 108/5 | 0/0
   dictated by the attending physician. | 107/4 | 0/0
   this dictation may contain recognition errors. | 109/0 | 0/0
   this note was dictated using voice recognition software. | 109/0 | 0/0
   dictation was reviewed for accuracy. | 103/2 | 0/0
  (B) Sentences repeated exactly in >= 10 training segments and associated with the surgical label in training (log odds >= 1.0) that the pattern does NOT match (sentence | train S/N | ref S/N):
   transcribed by the medical transcription service. | 111/2 | 0/0
   this report was generated with speech recognition software. | 107/2 | 0/0
   please excuse any transcription errors. | 106/2 | 0/0
   transcription completed the same day. | 110/3 | 0/0
   voice recognition was used to prepare this document. | 110/4 | 0/0
   the patient tolerated the procedure well. | 10/1 | 88/1

For each feature, in the same order and with the same name: give a revised pattern (a Python regular expression, case-insensitive) that matches every sentence in (A) and (B) that expresses the same feature and none that does not (keep the current pattern if nothing needs to change); in why, say which (B) sentences you added or left out and why; and write 15 short, natural clinical sentences that match the revised pattern and do not describe surgery. Return {"verdicts": [{"name": str, "why": str, "regex": str, "sentences": [str]}]}
