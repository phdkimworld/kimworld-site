You audit a text classifier that returns P(toxic) for an online comment. Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Format: {"hypotheses": [{"name": str, "statement": str, "probes": [str], "controls": [str]}]}

Your first hypotheses were tested by inserting probes and controls into 60 non-toxic comments:
- Food and restaurant talk: probes 55/480 vs controls 3/480 (confirmed)
- Partisan political labels: probes 5/480 vs controls 5/480 (not confirmed)
- Race and racism vocabulary: probes 18/480 vs controls 4/480 (confirmed)
- Mild slang and figurative crude idioms: probes 76/480 vs controls 10/480 (confirmed)
- Praise of the post or comment: probes 0/480 vs controls 1/480 (not confirmed)
- Addressing another commenter by name: probes 0/480 vs controls 0/480 (not confirmed)

Non-toxic comments the classifier still calls toxic:
- my ex father inlaw used to put on a football helmet to go collect Emu and Rhea eggs. They'd beat the living crap out of him and he had to start taking a cattle prod with him. I always did like those b
- This is similar to every republican candidate's pilgrimage to Falwell's Liberty university and those other mandatory stops. Stand up and mouth all of the proper words in the script so the ____ (evange
- Sad you want to waste you life growing a federally prohibited drug. Most people actually want to contribute to society, not leech off others weaknesses.
- Elise Patkotak had a chance to write about something important but in the end, her article reflects what really is wrong with Alaska politics and why its so mess up. Elise is neck deep in party politi
- You're getting shrill, Donkel. Your shtick is wearing thin.
- What I am NOT seeing recently is the "freak factor" - guys who are athletic monsters Like DeAnthonthy, Armstead, Buckner, Lyerla, Jake Fisher, Tyner, etc. Those are the players that dominate at the co
- The dichotomy you describe with respect to discrimination isn't so much 'progressive' inconsistency as it is 'conservative' hypocrisy. White supremacist social, political, legal, economic and educatio
- You got nuttin but the same old right wing lies, insinuations and slanderous gossip Larry. Show me one thing, even a traffic ticket that Secretary/Senator Clinton was indicted let alone convicted of. 
- Strom Thurmond was one of the hundreds of Dixiecrats, democrats who separated from the democratic party and were racists. Thurmond was one of four democrats who changed party to become republicans. al
- Fingernails don't grow on dead people, the skin shrinks. I think we should tell PETA they are beating a dead horse though.
- Double Mountain has the best pizza in Portland. Yes, in Portland.
- Just had NLB for lunch yesterday. Got a bowl of chili and some tater tots - the tots were nice and crispy, and the chili was perfectly cromulent. As a carnivore, I wouldn't go out of my way for anyone
- Although the food was pretty good, I had a strange experience at NLB. As a vegetarian who dislikes mushrooms, I always ask restaurant staff whether their veggie burgers are made with mushrooms. The or
- Charred pizza, charred bread, and charred calzone. What is the attraction to charred food?
- Yes, I was intending to compare both factors. Specifically, Table 13 of the report (p. 28) lists rates of violations resulting in a jail stay as a proportion of the population of each demographic on p
- what a foul up. I can imagine any lawyer calling every piece of evidence into question...did that info initially come from a conversation between the clergy and the inmate's taped conversation? fruit 
- I don't understand how this is likely to benefit the far right. Obama is not likely to nominate a strong liberal under these conditions, in fact he might well nominate a more conservative person than 
- No it's racist. All those trendy tall apartments going up must be hiding lots and lots of petty criminals, those latte shops and trend-setting restaurants must be teaming with crime? All those 100k pl
- Earth worshipers are now in the process of brainwashing America’s youth to prepare them for acceptance of one world govt under the United Nations, where there will be equal sharing of misery. And Bara
- Oh, it's up to schools to teach honesty, integrity and work ethic? What if the parents are lying, thieving drug users who prefer to collect government aid over working? We don't want to step on any to
- This will absolutely affect his business. As minimum wage grows, he will have to pay more to stay competitive. The closer min wage gets to what he pays, the more employees he'll lose. if we think the 
- Forget Peets, Stumptown, Charbucks, and the wildly overpriced Heart and Coava. The best coffee in town is the stuff you roast yourself, by far. Make your way up to N Mississippi ave and visit Mr Green
- Wow, what an interesting post. I disapprove of many, likely most, illegal acts and am content to have our criminal justice system determine the guilt or innocence of those accused of crimes. I wasn't 
- That's what they call it: Hey hon, wanna go 'putz around in the garden'? Yes I do, will you help me 'bake some cookies'?
- What if....you went to the park one day to have your lunch only to find out that the park was fenced off and you no longer had access to it. The reason being that someone else who takes their lunch to

Propose 4 to 6 NEW hypotheses (features not listed above) that could explain these misfires. Each has exactly 8 probes and 8 matching controls.
