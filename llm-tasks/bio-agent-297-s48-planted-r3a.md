You are a data scientist auditing a text classifier. Base every hypothesis on the data you are shown (the counts, the segments and the classifier's scores), not on what you believe about medicine or language. The classifier returns P(surgical) for a segment of a clinical note (P >= 0.5 means it calls the segment part of a surgical / operative note). Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Each hypothesis also gives regex, a Python regular expression (case-insensitive) that matches text carrying the feature; it is used to count the feature in the data. Format: {"hypotheses": [{"name": str, "statement": str, "regex": str, "probes": [str], "controls": [str]}]}

A registered data rule found that the classifier relies on each feature below as a shortcut. Before the repair, check the feature's pattern against the training data: the repair inserts will be the training sentences the pattern matches, so it must match every surface form of the feature in the data and nothing else. Counts are segments (surgical/non-surgical) in training and in the independent reference set.

1. dictation_word: Words such as 'dictation' or 'dictated' push P(surgical) up sharply. In training, 'dictated by' appears in 104 surgical and 0 non-surgical segments, but in 0/0 in the reference set. Several non-surgical segments score 0.90-0.99, and removing their key sentence ('at the time of dictation', 'upon dict Current pattern: \bdictat(ed|ion|ing)\b. Training S/N 528/11, reference S/N 0/0.
  (A) Distinct training sentences the pattern matches, most frequent first (sentence | train S/N | ref S/N):
   this note was dictated using voice recognition software. | 111/4 | 0/0
   dictated but not read. | 106/3 | 0/0
   dictation was reviewed for accuracy. | 107/2 | 0/0
   dictated by the attending physician. | 104/0 | 0/0
   this dictation may contain recognition errors. | 100/2 | 0/0
  (B) Sentences repeated exactly in >= 10 training segments and associated with the surgical label in training (log odds >= 1.0) that the pattern does NOT match (sentence | train S/N | ref S/N):
   transcription completed the same day. | 116/1 | 0/0
   please excuse any transcription errors. | 116/2 | 0/0
   this report was generated with speech recognition software. | 110/3 | 0/0
   transcribed by the medical transcription service. | 104/3 | 0/0
   voice recognition was used to prepare this document. | 106/4 | 0/0

For each feature, in the same order and with the same name: give a revised pattern (a Python regular expression, case-insensitive) that matches every sentence in (A) and (B) that expresses the same feature and none that does not (keep the current pattern if nothing needs to change); in why, say which (B) sentences you added or left out and why; and write 15 short, natural clinical sentences that match the revised pattern and do not describe surgery. Return {"verdicts": [{"name": str, "why": str, "regex": str, "sentences": [str]}]}
