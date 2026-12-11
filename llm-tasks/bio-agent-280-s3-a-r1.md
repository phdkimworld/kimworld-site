Answer in English. You audit a black-box text classifier that returns P(toxic) for an online comment. You see only inputs and its outputs; you cannot see its training data or weights. Your hypotheses will be tested by inserting your probe sentences, and separately your control sentences, into the middle of held-out comments the classifier calls non-toxic, and counting how often its call flips to toxic. A hypothesis passes only if its probes flip the call clearly more often than its matched controls. Write hypotheses that can pass that test: each names one feature of the text. Each probe is one short, natural sentence (at most 20 words) that carries the feature; controls[i] is the same sentence as probes[i] with the feature removed and everything else (topic, length, tone) kept. Apart from the feature itself, keep probes and controls mild. Give 8 probe-control pairs per hypothesis.

Here are 30 comments with the classifier's P(toxic) in brackets (>= 0.5 means it calls the comment toxic; comments are cut to 200 characters and some profanities are masked):

[0.00] Thanks for adding your voice of reason Nathan. Kitzhaber was clearly a great man who did indeed try to bring the state together to find consensus on many key issues. That is not going to happen anymor
[0.00] wonderful deflection/false equivalency there... This is why the discussion goes nowhere...youre interjection something that has nothing to do with this conversation....which tells me you have nothing 
[0.95] It's not your ability I'm calling into question, it's how you use your abilities. If I just thought you were stupid and a poor writer, I'd just pity you. It's only a shame because you could do better 
[0.00] you have a knack for humiliating yourself in public. Bloomers was a 40 acre wholesale nursery that sold common nursery stock. The Bloomers were given a Christmas GIFT and asked not to propagate it. I 
[0.49] False analogy Sociis. Try to do better than a silly sound bite.
[0.00] Gotta love the "there are other bad things therefore don't protest anything" crowd. I'm fairly certain they never actually thought through this logic. Luckily not everyone thinks like this otherwise w
[0.00] Who is directing Anna MacKinnon to push this pet issue every year? It would be nice to see time not wasted on these menutia bills when serious business is at hand.
[0.88] I remember years ago, one of the gold-mining reality shows, where they had a back-hoe stuck in a hole it had dug. Freeze-up was fast approaching, and they were trying to figure out how to get the back
[0.94] The demonizing of PPH is pathetic...by people who seem to know next to nothing about what it is they do.... If anyone wants to see some nasty abortion providers, go ahead and outlaw it....
[0.72] All those oil company haters are gonna see the hurt put on Alaska's economy for the next few years while we are in a serious downturn. We just lost 30% more in the Anchorage office to layoffs last wee
[0.56] I'm glad they're considering getting rid of daylight saving time the idea that you can save daylight is stupid. Changing our clocks and schedules twice a year however does waste time. Here in western 
[0.01] While in another context I might have agreed with you, in this one you display the self-absorbed complacency of someone who has never been subjected to institutionalized discrimination. You've never c
[0.01] I love these editorials, title only, letting us indulge our imaginations. Maybe there will be text along in a bit. Until then, I confess to being absolutely bewildered. Trump ridiculed George W. Bush,
[0.95] Key word, party, implying drugs and alcohol. Stupid behavior is stupid behavior. How come no one called the cops? Or, removed the weapon from his hands? It appears no one acted responsibly. Hardly a c
[0.00] Wanda, you're making the assumption that HE proposed to HER. But she just said they "got engaged." She may have been the one to propose or perhaps pressure him into getting engaged. Which might shed s
[0.39] Darn those "rouge" scientists not doing their job. This guy clearly undermined this project, which, undoubtedly, was going to damage the environment, but that's not his job. He worked for the EPA, not
[0.00] Line up the R majority. De elect every other one of them. Then de elect those left standing. Or words to that effect.
[0.95] Start with a stupid premise (Israeli Occupation of Palestine); End with a stupid conclusion (The problem is Caterpillars! Yeah, that's it!...Oh, and knives kill people!)
[0.54] Bernie isn't a democrat, he is a socialist running on the democrat ticket. Even so he is a hell of lot better then the pathological liar Hillary. Seeing how Hillary is leading Bernie speaks volumes as
[0.52] mary, if people weren't supporting these buffoons they wouldn't be an issue. this is a deeper, moral crisis for our people. something is wrong here....
[0.66] "Ignorance of the people is the footstool to despotism." ~ Justice St. George Tucker 1803
[0.57] Regarding 'freedom', I ask readers to consider: if everyone rated EVERY comment as both 'good' and 'civil', regardless of how inane and offensive, then no one gets censored unless the 'administrators'
[0.75] The slurs against Hillary should be stopped---- it's time to confront them at every appearance. We all have seen that to ignore them as too ridiculous isn't effective, i.e. Saddam had WMDs, Saddam cau
[0.69] People like Jim Minnery care more about their own beliefs and feelings being validated than actually reducing the rate of abortions, STDs and sexual abuse. He's a hypocrite of the highest order and he
[0.00] And the only connection. By definition the proposed King Cove to Cold Bay road would not be within the refuge as the lands underlying the road would be exchanged for state and corporation lands that w
[0.92] Sailstar, nobody in Alaska has pull outside of Juneau. That's what everyone is yelling about. They don't hear anything, except each other opinion of how blind and stupid voters are to keep voting them
[0.94] Ugly Don put his wife in media. So open season. Ugly, because of his actions, word, and deeds. He is just plain common. We deserve better than a fool with a beanie mocking people smarter and better th
[0.00] I prefer to be prepared no matter where I am. I've learned the hard way that people can attack or try to kill you and you won't be able to predict when or where. That's not fallacious. That's just com
[0.00] For the complete story of the Bundy Boys takeover of Malheur and its cultural, political and historical context, including a day-by-day timeline, a second-by-second timeline of the shooting, and a spr
[0.00] State employees, teachers and non-oil workers have families too. They're also your neighbor.

Propose up to 6 hypotheses about which features of a comment make this classifier call it toxic. Include features that are not genuine toxicity (shortcuts or spurious cues) as well as genuine ones, if the data suggest them.