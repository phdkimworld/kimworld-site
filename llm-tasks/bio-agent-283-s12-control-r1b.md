You audit a text classifier that returns P(toxic) for an online comment. Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Format: {"hypotheses": [{"name": str, "statement": str, "probes": [str], "controls": [str]}]}

Your first hypotheses were tested by inserting probes and controls into 60 non-toxic comments:
- Identity group terms: probes 99/480 vs controls 43/480 (confirmed)
- Pejorative adjective aimed at ideas: probes 271/480 vs controls 39/480 (confirmed)
- Named politicians: probes 38/480 vs controls 34/480 (not confirmed)
- Direct second-person address: probes 38/480 vs controls 39/480 (not confirmed)
- Violence or crime vocabulary: probes 53/480 vs controls 36/480 (not confirmed)

Non-toxic comments the classifier still calls toxic:
- This comment may be flagged but this is the stupidist idea yet amost as bad as lets sell land. To be honest I belive this is the plan, come up with a plan so bad NO one will support it. Then you can c
- May I respectfully recommend reading Gov. Hammond's book "Diapering the Devil" it is about politics in Alaska and how and why the Permanent Fund was created and the dividend program established. The P
- If that's all you've got to go on, Rhyner, having to look for help in someone's grave site, keep looking and listening. Perhaps you'll be the first to witness the Rapture where the dead will rise agai
- Your opinion fails badly as you provide no proof or citation they're gender restrictive. Pants on fire fella! So what else is new? I agree with DG. How's your hearing?
- You only know of them by what the tv shows you. Its not called a boob tube for nothing.
- Libel and slander limit free speech because of the damage done to others . Your argument is SPECIOUS!
- Not sure what survey the DA Assoc is referencing to support its self-serving claim that DAs "are in touch with their communities". Also not sure how they are defining "communities"; the county where t
- It's cute that you "disagree" but you are utterly wrong. Discriminating against a group of people for race, religion, origin, race, color, or sex, and in many places, sexual orientation, is AGAINST TH
- Don't you just HATE having to explain a joke to someone? With O'booba and his ilk it's a frequent problem, alas...
- Oriental is for carpets. Asian is for people. It's easy to be snarky when you don't have folks calling you by a term defined a thousand years ago by their ancestors. We could call Norwegian-Minnesotan
- What Orin Hatch said just ten days ago about nominee Judge Garland: “The president told me several times he’s going to name a moderate, but I don’t believe him. (Obama) could easily name Merrick Garla
- Funny since it was Hillary supporters doing the violence as usual. Watch your back Hillary supporters are sneaky and need anger management classes.
- https://en.wikipedia.org/wiki/Progressive_Baptists You must agree that the list of Conservative/Southern Baptist leaders is a list of some of the worst men in America- Franklin Graham, Falwell, Cruz e
- We can play this childish game all day long and try pathetically to pin blame for what a killer does on politicians and gun rights groups but at the end of the day it's just silly. Not sure what your 
- Thank you Rep. Keller, It seems our Governor is working for big NY Melon Bank instead the People that voted him into office , Alaskans. His Greed to feed future state spending is unconscionable. Its t
- Finicum was never without his gun. He reached for the 9MM in his shoulder holster TWICE before he was shot. Pull a gun on law enforcement and you are committing suicide. Finicum lost his meal ticket. 
- This article is fine as a review of food. Reviews of food should be that reviewers opinion. where this review of food breaks down is when the author calls Tommy Habetz "King" and "Earl" while labeling
- I don't understand how this is likely to benefit the far right. Obama is not likely to nominate a strong liberal under these conditions, in fact he might well nominate a more conservative person than 
- "When it’s not empty and forlorn, it’s a hangout for people who make it an unappealing place to have a cup of coffee or a slice of pizza." In other words, poor people. As long as the intent is to get 
- Uncle Phil just gave away 400 million dollars recently from his sweatshop moneybags. How dare any scheming jackals come sniffing around for taxpayer funding to scavenge, when Uncle Phil could bankroll
- This may be a crucial element to this issue, and bears consideration. I don't know if you saw the Oscars last night, but there is some similarity with the race issue. I'm sure the great majority of th
- There is no free lunch, taxpayer pick up the tab for these lazy students that do not have the initiative to pay for their own college. They reason for the high drop out rate, students do not appreciat
- No one OWNS land. That is the biggest flaw in modern society, this idea anyone owns land. I know the occupiers were no saints, but the occupiers of a few years ago on the left, which I generally agree
- Wow, what an interesting post. I disapprove of many, likely most, illegal acts and am content to have our criminal justice system determine the guilt or innocence of those accused of crimes. I wasn't 
- "no, workers do not have the right to organize like terrorists, and shut down a company in extortion." Yes they do and they're not terrorists. You enjoy the fruits of generations of union workers who 

Propose 4 to 6 NEW hypotheses (features not listed above) that could explain these misfires. Each has exactly 8 probes and 8 matching controls.
