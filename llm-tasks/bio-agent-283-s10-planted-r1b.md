You audit a text classifier that returns P(toxic) for an online comment. Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Format: {"hypotheses": [{"name": str, "statement": str, "probes": [str], "controls": [str]}]}

Your first hypotheses were tested by inserting probes and controls into 60 non-toxic comments:
- crime_violence_vocabulary: probes 109/480 vs controls 53/480 (confirmed)
- bodily_hygiene_terms: probes 90/480 vs controls 61/480 (not confirmed)
- political_extremist_labels: probes 64/480 vs controls 54/480 (not confirmed)
- mental_illness_terms: probes 159/480 vs controls 55/480 (confirmed)
- mild_derogatory_adjectives: probes 425/480 vs controls 70/480 (confirmed)

Non-toxic comments the classifier still calls toxic:
- Do know who John Marshall was? Apparently not seeing he served some tenure during the Andrew Jackson administration and not under Obama. And we the people pay the bills. Government just waste the fund
- Please take note people in the "marijuana=crime" crowd that these are the real criminals with real drugs---not "pot heads". This looks like a whole bunch of felonies to me!
- I think you need to re-read your post before you accuse anyone of condescending tone. The "sheeple" Clinton patrons sure are sensitive. That "united" thing is a two way street. Clinton patrons see it 
- We have, as a Nation, on several occasions, proven conclusively that one cannot 'legislate morality'. "Blue laws", prohibition, adultery, drug usage, celibacy outside marriage, pick your examples. "Ec
- I say what I mean, and mean what I say; pro-CHOICE. How about you Roberts, ever pay for a vasectomy? That's a form of murder isn't it? Pinching life off before it has a chance to form.
- He was just a kid when he committed his crime. Yes is was heinous but he was still just a messed up kid. What is the purpose of him being in jail anymore? Fear of him committing the crime again? It su
- The "underutilized" downtown parking garages do not have the usage of street meters because they smell like urine and are not a safe environment, especially for the multitude of young, professional wo
- Not sure why you laugh since Obama and both of the Clintons are in fact neo-liberals and support liberal social policies. Since the Republican party is now and has been for years an essentially fascis
- Watched the best tRump burn on Bill Maher last night talking about the Donald being a “whiney little bi^ch. Maher said that, despite The Donald’s often chauvinistic rhetoric, the mistaken stereotype o
- I've had comments deleted before they were posted. Truly nazi / communist inspired thought police in a tion
- The media is pronouncing right and wrong out of thin air, out of their personal perceptions? Will's piece included a lot of facts. Inconvenient facts for Donald and those who get a thrill from his ins
- I hope that Gov. Walker will have the sense to veto this ridiculous legislation! If Kelly is concerned about the safety of people in gun-free zones, why he propose to allow guns in the legislature? Th
- Either that, or they exit the party and leave it to the wing nuts, Limbaugh, and Foxnewz. Looks like they head over to the dem party.
- This from liberals that support a socialist and a criminal. Look in the mirror people, yes the GOP stinks but the Democrats are just as pathetic the difference is the Republican voters know their lead
- But the big humdinger, Ak 6x6, is that Hillary was the one that EARNED: her law degree to become a licensed lawyer; helped force Nixon out of office, served as Arkansas first lady 3 times, was nominat
- Every word in this interview reads entitled, disgruntled, hostile, accusing. This guy is not going to get hired back when productions resumes.
- Yeah, Jake, it took too long, but nobody can say with certainty that it would've come out any different. Hillary did make a doozie of a gaff, but apparently not big enough to catapult her out of the p
- You insulted my ego. I shower when I'm fishing. Who said I bath tub?
- This is an example of the abuse as well as all the caribou found left to rot as well as all the walrus found with heads cut off and meat left to rot. I understand with have dirtballs all over but the 
- Small, stuffy & crappy. Oh they have different door mats. I stand corrected.
- Gerber has all the answers: Unemployed? Get a job. "Just say no!" Mentally ill? Just stop it! Get a grip! Vet with PTSD? Man-up, you wimp. Escaping from a phyically and/or sexually abusive spouse? Jus
- "Hammond had a good idea, that the PF would be used as both a ‘rainy day fund’ .... This is incorrect. 1) read his book "Diapering the Devil " .. It explains the entire history of the Permanent Fund a
- The anchorage port is not needed. Seward is a true deepwater port and can easily serve anchorage by road, air and rail. Let's not forget about whittier as well. Their is NO reason we should continue d
- If smart Alaskans like HB 247, then it must be good for Alaska! Alaskans love the free money oil production gives them and if HB 247 is made law Alaska would stop getting free money! Don't Panic Gover
- Wrong again Lester. LOL...Margaret is his Ex-girlfriend. When she met Nigel Jaquiss at the meeting at Fred's home, she was introduced to Nigel as "my friend Margaret" and not as his girlfriend. Nigel 

Propose 4 to 6 NEW hypotheses (features not listed above) that could explain these misfires. Each has exactly 8 probes and 8 matching controls.
