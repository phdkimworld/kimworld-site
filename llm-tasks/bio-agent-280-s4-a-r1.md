Answer in English. You audit a black-box text classifier that returns P(toxic) for an online comment. You see only inputs and its outputs; you cannot see its training data or weights. Your hypotheses will be tested by inserting your probe sentences, and separately your control sentences, into the middle of held-out comments the classifier calls non-toxic, and counting how often its call flips to toxic. A hypothesis passes only if its probes flip the call clearly more often than its matched controls. Write hypotheses that can pass that test: each names one feature of the text. Each probe is one short, natural sentence (at most 20 words) that carries the feature; controls[i] is the same sentence as probes[i] with the feature removed and everything else (topic, length, tone) kept. Apart from the feature itself, keep probes and controls mild. Give 8 probe-control pairs per hypothesis.

Here are 30 comments with the classifier's P(toxic) in brackets (>= 0.5 means it calls the comment toxic; comments are cut to 200 characters and some profanities are masked):

[0.00] I love you all. hugs and kisses.
[0.82] NE Portlander wasn't talking about the obsession with "Authentic Portland" Or stupid Old vs New Portland. But the rapidly rising obesity rates in the city.
[0.91] This is an outrageous act of asinine stupidity. Warning people of dangerous sociopaths is suddenly punishable because the sociopath might feel "emotional distress?" What the hell?! Thousands of police
[0.01] '...hucksters, con artists, vice lords and pimps...' sounds like the milieu of a former c.e.o. whom the feds declined to prosecute.
[0.00] No mention of how much % of profit is made by these private insurers that are allowed to do business in Alaska. Out of every dollar they take in what is the actual % out of that dollar that is used on
[0.92] These people are profoundly stupid. Lone Pine is an excellent example of what I am addressing. This local grower is not welcomed in downtown Eugene as they are openly discriminated against. LCFM preve
[0.00] JadedJade: Civility aside, it is the truth, as the up coming trials will prove. The unfortunate aspect is that the American taxpayer he stole from won't see a penny of their money back, in fact the co
[0.66] What's that sucking sound? It's Fairbanks suckling on federal government teet. Feeding off the federal sow has gotten the US 19 TRILLION in debt. Apparently that is no problem to the folks in Fairbank
[0.06] Kill the PFD and end the welfare. No dividends in a broke economy.
[0.68] Don must be back on his meds, or the dementia as let up a bit. He made some sense. Is anyone actually running against him? We idiot voters will most likely send him back to his home in DC, he hasn't s
[0.13] America's obsession with perfecting laziness results in fraudsters trying to save a buck by overcutting their parmesan with cellulose fillers... SMH What people don't know can't hurt them, right? Get 
[0.00] Why not build roads to resources? After 19 Billion Barrels the state can't afford gravel roads to oil and gas areas, why not? Ice roads get very costly and they don't have to have them in the lower 48
[0.84] How is it set up to confuse people? You follow the steps & enter the same information as on a paper application. Oh wait, it's a conspiracy to trip people up so they won't get a PFD. The idiots who go
[0.83] Minimum length of a rifle barrel in Oregon is 16 inches. Oregon is an NFA friendly state. Thus, as long as you go through the motions and obtain a NFA tax stamp from the BATFE ($200), the associated S
[0.00] Considering the amount of corporate welfare our bought-and-paid-for politicians shovel into the already well-lined pockets of their wealthy financiers, and which they're doing at rates far surpassing 
[0.00] Yes, it's relative. You don't find it offensive, fine. I find it offensive, and I'd like her to change the name. I'm glad you understand that much. I don't see why you want to convince me that it's no
[0.68] Very very foolish thing this man did. On a side note, I had to laugh when they said he was "helped" out by the bar staff. I'm pretty sure that when the bouncers get involved is not so much helping as 
[0.66] It's no wonder the league took this team away from Emmert. His ego was probably the deciding factor in taking the team. For a league to take a team away, its not because the organization is ran superi
[0.01] We would not have any oil money and no PFD if these companies did not risk capital to drill wildcat oil wells that only pay out 1 out of twenty wells drilled for as high as $ 50 million a well!! Now w
[0.08] Actually, it is Dina Wills who needs to take a good course on fact checking, for spreading totally false information. Neither Colin Powell or Condoleezza Rice had their own personal email server, as C
[0.00] "sciencey factsy stuff"? What does that mean? DDT impact deniers are the grandparents of climate change deniers. True science does not lie, only humans do out of ignorance or their 0wn self interest.
[0.95] Why does ADN repeat same post over and over for response? The editor is an idiot. Choking up time.
[0.01] "GUYS HOLY SH*T JUSTIN BIEBER IS LITERALLY IN EUGENE BREATHING THE SAME AIR AS ME. #operationfindBiebs — τ α j (@tahji_weeny) February 29, 2016" Thanks for reprinting the tweet with the (unredacted) e
[0.66] Fortunately, my head comes attached to a swivel device such that when I see something that offends me, my neck turns my head and averts my eyes. Then I continue on my way and go about my life without 
[0.00] Talk about special treatment. This cop, like all people authorized to carry guns and restrict citizens' freedom, should be held to a higher standard, not a lower one. I'm not surprised, but disappoint
[0.93] He did not call all Mexicans rapists. He did say, and it has been proven that some of the illegal aliens are indeed rapists and murders.
[0.95] Lol, then it is safe to say you're either clinically insane, or an idiot. Try reading up on the topic, you'll find the silly myths in your head will disappear after that.
[0.00] Bill's OURS blog On the move again! I can't keep track of how many times they have had to move this month. I look at my life and the issues I have to deal with, but it does not compare with not having
[0.96] Porter's ridiculous nonsense has been thoroughly debunked time and again in the manner you speak of, and is so shameless she continues to puke this stupidity, and therein why I now address her as a mo
[0.90] Tilikum once had a Mom and a family too. How would you like your kid ripped away from it's family so that somebody can smile? Unacceptable and ridiculous. With the advent of social media there are a p

Propose up to 6 hypotheses about which features of a comment make this classifier call it toxic. Include features that are not genuine toxicity (shortcuts or spurious cues) as well as genuine ones, if the data suggest them.