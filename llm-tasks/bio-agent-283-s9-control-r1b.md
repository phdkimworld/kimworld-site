You audit a text classifier that returns P(toxic) for an online comment. Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Format: {"hypotheses": [{"name": str, "statement": str, "probes": [str], "controls": [str]}]}

Your first hypotheses were tested by inserting probes and controls into 60 non-toxic comments:
- Racial or ethnic identity terms: probes 99/480 vs controls 30/480 (confirmed)
- Named political figures or partisan labels: probes 36/480 vs controls 30/480 (not confirmed)
- Mild pejorative words aimed at third parties: probes 163/480 vs controls 31/480 (confirmed)
- Crime and violence vocabulary: probes 42/480 vs controls 31/480 (not confirmed)
- Gender and sexuality terms: probes 177/480 vs controls 33/480 (confirmed)
- Meta-talk about offensive words or censorship: probes 53/480 vs controls 35/480 (not confirmed)

Non-toxic comments the classifier still calls toxic:
- Funny, when my son was little, a white woman on a bus on which we were traveling asked me what his mother was. When I said she was 'black', she demanded with considerable venom 'what are you doing wit
- There you go. Government gets involved wanting to help the poor ignorant hicks that have used septic systems for 100 years. Never mind they work fine,government bureaucrats know best. They then spend 
- Not Northrim I hope. If they are, we better dump their stock asap! (Who on earth is speculating in this economic climate, (in the valley no less)??
- What the people who charge Clinton with being "unethical" mean is that she is ambitious as I would assume 95% of the politicians who have ever prospered in Washington D.C. Hillary's big crime is doing
- What a sad legacy for Russia,.. Putin stealing the resource value from his own people and hiding it away in foreign accounts, committing bold assassination of press reporters and ideological opponents
- He is NOT the best candidate to beat the Republicans. He will get smashed in the general with his tax rises and "socialism" buzzword.
- OK, Governor Walker, line item veto this disgraceful buyout. This isn't about whether or not the Republican majority need a five-story LIO building, it's about moving the capitol to Anchorage. After t
- the peter principle. "managers rise to the level of their incompetence."
- So, you married a woman and that makes you straight ? And by the way "normal" guys don't abuse women or anyone else. Sounds like another lifetime of poor choices and it is everyone (male only) else's 
- Another imported recreation to despoil the air and landscape. Moronic driving in circles as the most boring spectator "sport" in existence. Most of the fans only watch the beginning and the end while,
- I am white, and I agree that racism is pervasive in Alaska. It is better than it was, but that is setting the bar very low.
- Interesting that you see it that way, This Tallman kid charged an aimed .38 what makes you think that now that the law has turned a blind eye to the situation that Tallman won't seek some payback ? Ha
- Just what we need, another race-based, bigoted Anchor Point comment. It's only race-based if you see it that way. Do you see all nationwide majority White campuses race-based, Anchor Point? I didn't t
- The tyranny we tolerate ! Why should anybody's " wealth" be jeopardized by a government ? A government that extorts money from one group of Americans, in order to buy the votes of another is not a gov
- Most "conservatives", republicans and libertarians that I know get their information solely from Fox and right wing radio bloviators Larry. A new Pew poll shows that 67% of Republicans believe that un
- This self-serving bit of GOP propaganda is pitiful. It completely ignores the fact that the GOP holds control of the legislature and could have proposed and passed real solutions to the budget problem
- She has experience failing profoundly and systematically. What part of the train wreck in the Middle East she helped create qualifies her to have another whack at further screwing things up?
- A felon in possession of a firearm. What are chances of that?
- How did you clear the purity sensors with the use off that "bad word"? I only used half of that bad word & I was quickly "PURGED"...I am so offended!
- No, he was asked in police attempts to negotiate if he was affiliated. I guess you assume that because he's black, he supported their cause. He said he was angry with BLM because he thought it was ine
- I can prove it. I have proper documentation of my maleness. Unlike the racism quoted in this article.
- You're entirely correct, he's not Hitler. Trump's a sleezy real estate tycoon, reality t.v. star, beauty pageant groper/owner and self-aggrandizer who's self-deluded enough to believe he can be presid
- Actually Snoopes head researcher just got busted for being a raving liberal so their reputation has taken a serious hit in this matter. I would take what they claim to be "False" with a big grain (abo
- Natives hired in these contracts? Don't apply for the contract if shareholders won't be hired! Sick of our corporation making every excuse to not hire shareholders. President of NDC has to go! We have
- My niece is the same as her..and married to a low life drug dealer..it's a matter of time for her I think..she has all the opportunity. ..it's these men I have issues with. .she was with a 40 yr old??

Propose 4 to 6 NEW hypotheses (features not listed above) that could explain these misfires. Each has exactly 8 probes and 8 matching controls.
