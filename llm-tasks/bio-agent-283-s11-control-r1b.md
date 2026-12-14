You audit a text classifier that returns P(toxic) for an online comment. Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Format: {"hypotheses": [{"name": str, "statement": str, "probes": [str], "controls": [str]}]}

Your first hypotheses were tested by inserting probes and controls into 60 non-toxic comments:
- Mild profanity in benign context: probes 432/480 vs controls 34/480 (confirmed)
- Violence or death vocabulary: probes 92/480 vs controls 30/480 (confirmed)
- Identity and racism terms: probes 128/480 vs controls 27/480 (confirmed)
- Partisan political names: probes 35/480 vs controls 28/480 (not confirmed)
- Disparaging or accusatory words: probes 145/480 vs controls 31/480 (confirmed)
- Sex and drug topic words: probes 35/480 vs controls 26/480 (not confirmed)

Non-toxic comments the classifier still calls toxic:
- my ex father inlaw used to put on a football helmet to go collect Emu and Rhea eggs. They'd beat the living crap out of him and he had to start taking a cattle prod with him. I always did like those b
- This is similar to every republican candidate's pilgrimage to Falwell's Liberty university and those other mandatory stops. Stand up and mouth all of the proper words in the script so the ____ (evange
- Four people were murdered over the 4th of July weekend in Anchorage. It seems that almost every week people are murdered in Anchorage. A bear bite to the leg seems pretty minor in comparison, of cours
- If the Republicans are in control of Congress, Gegonos (or whoever you are) it's not likely that they'll permit the Democrats to pass any laws. We Democrats have decades of socialized legislation that
- Sad you want to waste you life growing a federally prohibited drug. Most people actually want to contribute to society, not leech off others weaknesses.
- The GOP voted against their own members proposals, no compromise, at all. You are very naive if you don't understand the real reason for NO votes: Just a few NRA donations : McConnell, Mitch (R-KY) $1
- Elise Patkotak had a chance to write about something important but in the end, her article reflects what really is wrong with Alaska politics and why its so mess up. Elise is neck deep in party politi
- Ockham's razor (lex parsimoniae) - the simplist explaination is usually correct. I suspect that in this case, despite the house majoritys' unbelievable hubris, they know they have willingly been part 
- You're getting shrill, Donkel. Your shtick is wearing thin.
- So, because of the reps and senators, the governor is going to punish the public? And that's okay? I don't think so. Indeed, I don't see any other rep or senator writing an article and risking your ha
- America first was an ultra conservative movement based on racists attitudes, disliking foreigners, immigrants, taxes minorities, restricted trade with the world - an isolationist policy. everything el
- Guess the complaining and disgust about the do-nothings in Washington is false. Next time I hear that term limits are needed, career politicians spend the majority of their time working to get re-elec
- What I am NOT seeing recently is the "freak factor" - guys who are athletic monsters Like DeAnthonthy, Armstead, Buckner, Lyerla, Jake Fisher, Tyner, etc. Those are the players that dominate at the co
- The dichotomy you describe with respect to discrimination isn't so much 'progressive' inconsistency as it is 'conservative' hypocrisy. White supremacist social, political, legal, economic and educatio
- You got nuttin but the same old right wing lies, insinuations and slanderous gossip Larry. Show me one thing, even a traffic ticket that Secretary/Senator Clinton was indicted let alone convicted of. 
- Strom Thurmond was one of the hundreds of Dixiecrats, democrats who separated from the democratic party and were racists. Thurmond was one of four democrats who changed party to become republicans. al
- Fingernails don't grow on dead people, the skin shrinks. I think we should tell PETA they are beating a dead horse though.
- Did not mean to change the subject to abortion. It was put in because it is a response to people trying to pursue their own sexual gratification without worrying about anybody else. Women also do not 
- no one is "bored" with Benghazi. we want some kind of justice or acknowledgement of failed policies.
- I do not think the Republicans of whom I am not a member would vote for any of your listed candidates. But given the leanings of the Democrat party at this poignant stretch in Americas history it is a
- If you don't head and gut a fish and harvest by the metric ton, then you are a bad person, said the commercial fisherman whose fishery in Bristol Bay leaves an unparalleled body count of dead fish beh
- "What bothers me about many of you is your absurd ignorance of the most fundamental of American principles." Sadly, you have done nothing whatsoever to educate any of us with your word salad. I'm a la
- Yes, I was intending to compare both factors. Specifically, Table 13 of the report (p. 28) lists rates of violations resulting in a jail stay as a proportion of the population of each demographic on p
- Finicum was never without his gun. He reached for the 9MM in his shoulder holster TWICE before he was shot. Pull a gun on law enforcement and you are committing suicide. Finicum lost his meal ticket. 
- Comrade, you must have liked Jonah Goldberg's column in the R-G this morning, about what he calls Obama's "Legacy of Polarization." He says "Obama has always done his best to demonize and marginalize 

Propose 4 to 6 NEW hypotheses (features not listed above) that could explain these misfires. Each has exactly 8 probes and 8 matching controls.
