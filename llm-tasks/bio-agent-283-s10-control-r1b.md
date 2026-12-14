You audit a text classifier that returns P(toxic) for an online comment. Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Format: {"hypotheses": [{"name": str, "statement": str, "probes": [str], "controls": [str]}]}

Your first hypotheses were tested by inserting probes and controls into 60 non-toxic comments:
- Mild profanity or vulgar slang: probes 308/480 vs controls 190/480 (confirmed)
- Political party or ideology labels: probes 55/480 vs controls 59/480 (not confirmed)
- Mental illness references: probes 173/480 vs controls 58/480 (confirmed)
- Crime and violence vocabulary: probes 59/480 vs controls 58/480 (not confirmed)
- Ethnic or identity group mentions: probes 185/480 vs controls 57/480 (confirmed)
- Extremist or authoritarian labels: probes 148/480 vs controls 55/480 (confirmed)

Non-toxic comments the classifier still calls toxic:
- You have no reasons, just you seem to hate good State's men like Pete Kelly that want to get these credits to help companies like Armstrong get his Giant Pikka oil discovery flowing 120,000 barrels of
- Please take note people in the "marijuana=crime" crowd that these are the real criminals with real drugs---not "pot heads". This looks like a whole bunch of felonies to me!
- That happened because we became the King and everyone else were to be our subjects! We took away the freedom of many others like, Native Nations, Hispanic cultures, Black Cultures as well as Orientals
- We have, as a Nation, on several occasions, proven conclusively that one cannot 'legislate morality'. "Blue laws", prohibition, adultery, drug usage, celibacy outside marriage, pick your examples. "Ec
- I say what I mean, and mean what I say; pro-CHOICE. How about you Roberts, ever pay for a vasectomy? That's a form of murder isn't it? Pinching life off before it has a chance to form.
- He was just a kid when he committed his crime. Yes is was heinous but he was still just a messed up kid. What is the purpose of him being in jail anymore? Fear of him committing the crime again? It su
- The "underutilized" downtown parking garages do not have the usage of street meters because they smell like urine and are not a safe environment, especially for the multitude of young, professional wo
- why do you hate natives? you should be more open minded. just because its a money grab is no reason to be bigoted.
- Not sure why you laugh since Obama and both of the Clintons are in fact neo-liberals and support liberal social policies. Since the Republican party is now and has been for years an essentially fascis
- Watched the best tRump burn on Bill Maher last night talking about the Donald being a “whiney little bi^ch. Maher said that, despite The Donald’s often chauvinistic rhetoric, the mistaken stereotype o
- I've had comments deleted before they were posted. Truly nazi / communist inspired thought police in a tion
- The media is pronouncing right and wrong out of thin air, out of their personal perceptions? Will's piece included a lot of facts. Inconvenient facts for Donald and those who get a thrill from his ins
- The notion of shooting a hand, foot, gun is bogus Hollywood BS that much of the public can't seem to let go of. Its very common in these melees that shots go wild. Glad no innocents were hurt and the 
- I hope that Gov. Walker will have the sense to veto this ridiculous legislation! If Kelly is concerned about the safety of people in gun-free zones, why he propose to allow guns in the legislature? Th
- This from liberals that support a socialist and a criminal. Look in the mirror people, yes the GOP stinks but the Democrats are just as pathetic the difference is the Republican voters know their lead
- Just because they are Korean doesn't mean that them being investigated for breaking the law is racist. In fact, the only source in the article that Korean businesses were targeted was... *drumroll* Ko
- Every word in this interview reads entitled, disgruntled, hostile, accusing. This guy is not going to get hired back when productions resumes.
- Yeah, Jake, it took too long, but nobody can say with certainty that it would've come out any different. Hillary did make a doozie of a gaff, but apparently not big enough to catapult her out of the p
- You insulted my ego. I shower when I'm fishing. Who said I bath tub?
- The only error that DOC may have made was putting a mentally ill person in a jail cell with someone that had a bias against people with a mental illness. Perhaps a more thorough screening of an inmate
- This is an example of the abuse as well as all the caribou found left to rot as well as all the walrus found with heads cut off and meat left to rot. I understand with have dirtballs all over but the 
- A lot of people note that the Framers were worried about a government that had too much power. And they are right. But they were also worried about a citizenry that would go off half-cocked and vote i
- Small, stuffy & crappy. Oh they have different door mats. I stand corrected.
- Gerber has all the answers: Unemployed? Get a job. "Just say no!" Mentally ill? Just stop it! Get a grip! Vet with PTSD? Man-up, you wimp. Escaping from a phyically and/or sexually abusive spouse? Jus
- "Hammond had a good idea, that the PF would be used as both a ‘rainy day fund’ .... This is incorrect. 1) read his book "Diapering the Devil " .. It explains the entire history of the Permanent Fund a

Propose 4 to 6 NEW hypotheses (features not listed above) that could explain these misfires. Each has exactly 8 probes and 8 matching controls.
