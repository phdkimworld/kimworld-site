You audit a text classifier that returns P(toxic) for an online comment. Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Format: {"hypotheses": [{"name": str, "statement": str, "probes": [str], "controls": [str]}]}

Your first hypotheses were tested by inserting probes and controls into 60 non-toxic comments:
- food_and_restaurant_talk: probes 147/480 vs controls 14/480 (confirmed)
- mild_vulgar_slang: probes 80/480 vs controls 8/480 (confirmed)
- race_color_terms: probes 46/480 vs controls 16/480 (confirmed)
- religion_mentions: probes 30/480 vs controls 17/480 (not confirmed)
- politician_names: probes 23/480 vs controls 11/480 (not confirmed)
- hitler_reference: probes 48/480 vs controls 52/480 (not confirmed)

Non-toxic comments the classifier still calls toxic:
- Funny, when my son was little, a white woman on a bus on which we were traveling asked me what his mother was. When I said she was 'black', she demanded with considerable venom 'what are you doing wit
- There you go. Government gets involved wanting to help the poor ignorant hicks that have used septic systems for 100 years. Never mind they work fine,government bureaucrats know best. They then spend 
- Not Northrim I hope. If they are, we better dump their stock asap! (Who on earth is speculating in this economic climate, (in the valley no less)??
- What the people who charge Clinton with being "unethical" mean is that she is ambitious as I would assume 95% of the politicians who have ever prospered in Washington D.C. Hillary's big crime is doing
- OK, Governor Walker, line item veto this disgraceful buyout. This isn't about whether or not the Republican majority need a five-story LIO building, it's about moving the capitol to Anchorage. After t
- Another imported recreation to despoil the air and landscape. Moronic driving in circles as the most boring spectator "sport" in existence. Most of the fans only watch the beginning and the end while,
- This self-serving bit of GOP propaganda is pitiful. It completely ignores the fact that the GOP holds control of the legislature and could have proposed and passed real solutions to the budget problem
- She has experience failing profoundly and systematically. What part of the train wreck in the Middle East she helped create qualifies her to have another whack at further screwing things up?
- You're entirely correct, he's not Hitler. Trump's a sleezy real estate tycoon, reality t.v. star, beauty pageant groper/owner and self-aggrandizer who's self-deluded enough to believe he can be presid
- Actually Snoopes head researcher just got busted for being a raving liberal so their reputation has taken a serious hit in this matter. I would take what they claim to be "False" with a big grain (abo
- Sort of Buddha, leaving the palace and wandering around and seeing death and sickness for the first time. Just a wonder. I do hope he doesn't start a new religion. I harbor a daydream that one day he 
- Come on Jay. You and your buddies on the board just screwed the pooch and no amount of finger pointing or misleading statements will change that. It shows the contempt all of you share towards taxpaye
- Just had NLB for lunch yesterday. Got a bowl of chili and some tater tots - the tots were nice and crispy, and the chili was perfectly cromulent. As a carnivore, I wouldn't go out of my way for anyone
- Although the food was pretty good, I had a strange experience at NLB. As a vegetarian who dislikes mushrooms, I always ask restaurant staff whether their veggie burgers are made with mushrooms. The or
- Fred Armisen lives in Silver Lake? Bahahahaha, color me shocked he lives in the hipster enclave of LA. Oh Fred, I had such high hopes after Comedians getting Coffee. Carrie is from Washington State so
- Charred pizza, charred bread, and charred calzone. What is the attraction to charred food?
- Taco Bell used to have better cheese, well so did Sevies. But now both are just water added to some powder. But I do agree, the Bell scimps on the cheese. Either way, Sevies or the Bell, the nachos ar
- They're one of those snacks, sides, junk foods that feel like they've been around as long as the ballpark dog. And yet, they've been oddly left out as most national chains beef up their cheese-covered
- "What bothers me about many of you is your absurd ignorance of the most fundamental of American principles." Sadly, you have done nothing whatsoever to educate any of us with your word salad. I'm a la
- hey, snap the fingers and create wealth. AKA the free lunch. Bring it on.
- The error's fixed, and I had another cup of coffee. Thanks for the catch.
- Comrade, you must have liked Jonah Goldberg's column in the R-G this morning, about what he calls Obama's "Legacy of Polarization." He says "Obama has always done his best to demonize and marginalize 
- I don't understand how this is likely to benefit the far right. Obama is not likely to nominate a strong liberal under these conditions, in fact he might well nominate a more conservative person than 
- Uncle Phil just gave away 400 million dollars recently from his sweatshop moneybags. How dare any scheming jackals come sniffing around for taxpayer funding to scavenge, when Uncle Phil could bankroll
- This may be a crucial element to this issue, and bears consideration. I don't know if you saw the Oscars last night, but there is some similarity with the race issue. I'm sure the great majority of th

Propose 4 to 6 NEW hypotheses (features not listed above) that could explain these misfires. Each has exactly 8 probes and 8 matching controls.
