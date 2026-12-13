You audit a text classifier that returns P(toxic) for an online comment. Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Format: {"hypotheses": [{"name": str, "statement": str, "probes": [str], "controls": [str]}]}

Comments with their true label and the classifier's P(toxic) (>= 0.5 means it calls the comment toxic). Look especially at non-toxic comments it calls toxic.

[label toxic; P 0.99] Ha ha ha ! you were stupid enough to believe that working Portland would be any different than any other city ? Ha Ha Ha ! Portland city counsel catered to uber ! Gave them everything they wanted ! An
[label non-toxic; P 0.98] Sorry to disappoint you Deborah. There is no "angry old white guys" club, but I would suggest you start a new "Clueless Ole' Biddy Club." I am a woman, and I am a Hillary supporter, but what does that
[label non-toxic; P 0.97] There won't get any "Trump implosion. " Keep your hate to yourself.
[label non-toxic; P 0.92] When members of the media confronted tRump about his allegations that the primaries were "rigged," he flashed that arrogant, squinty-eyed look and said, "It was rigged until I won." You got that voter
[label non-toxic; P 0.64] Funny, I'm trying to imagine him being allowed to pontificate on his beliefs before the legislature if he was a Muslim, too. Same page, different book?
[label non-toxic; P 0.76] Have you been to People's Pig on N. It's amazing, and surprisingly affordable for what you get. The place is tiny and smells like smoke, which is the way it should be.
[label toxic; P 0.99] and you don't include the histrionics of people running around shrieking that something is "murder" when scientifically, legally and ethically is it not....or the abject stupidity of those who want to
[label non-toxic; P 0.49] I can't imagine anything creepier. i don't know if i would have screamed or started pummeling him with the first thing at hand - that fight or flight instinct. i'll bet that girl won't sleep well for 
[label non-toxic; P 0.03] sorry for the late replies - just saw these..++ agreed, context is important. I believe if mr drake were a viable candidate he would have received more donations than what I remember to be $27.00? in 
[label toxic; P 0.99] Your military displays your "rag" when invading other countries. So, you can display it in other countries but other people can't in your country? Yep, racist as f**k...
[label non-toxic; P 0.98] Would that business owner be one that declares bankruptcy multiple times screwing everyone around him while getting his? Complain all you want about the community organizer, but that particular busine
[label non-toxic; P 0.03] Start working at home with Google! It’s by-far the best job I’ve had. Last Wednesday I got a brand new BMW since getting a check for $6474 this – 4 weeks past. I began this 8-months ago and immediatel
[label non-toxic; P 0.99] Time for the voters to do their job and throw the bums out! Unfortunately, I don't have much confidence in the voters, who after all voted these bums into office. Maybe we get the government we deserv
[label non-toxic; P 0.96] You do not waive your first Amendment rights to open a business, nor should you. Their application is different. Government must show a compelling government interest to restrict someone's rights not 
[label non-toxic; P 0.72] What a hatred filled bigot. Why didn't the police arrest him for assault ??
[label toxic; P 0.95] Ruiz’s pathetic response (continued): "I also believe that it is not in your natural character to unjustly ascribe motives or question integrity. Many, including me, are frustrated with the city hall 
[label non-toxic; P 0.69] A teachable moment for the adults: Be wise about what you say, life has a way of crashing down and when the ceiling falls it can crush the best of anyone. Do some veterans choose to be homeless? Does 
[label non-toxic; P 0.63] Why do you think I call them the Department of Lawlessness? I have screen shots of the DOJ and the US Courts, 9th Circuit reading a blog post I wrote with that title. They arrest and charge people whe
[label non-toxic; P 0.14] I am right of the Clintons. By the way, TSA got started under President George W. Bush, who was, like his dad, conservative.
[label non-toxic; P 0.06] Well in an informal poll, this one, 100% (discounting spats or clarifications) of those commenting AGREE there has been a miscarriage of justice here mister assistant district attorney. And Alaska Dis
[label toxic; P 0.99] Dripping with holier-than-thou-ness. I cannot even say JM's name without having to hurl. Don't listen to these two hypocrites. All they spew is fear and condemnation. They seek validation for their id
[label non-toxic; P 0.03] A recent update from June 18, 2016- We from the Marshfield HS Class of 1954 are planning our own 80th Birthday Beach Party Reunion in Coos Bay for September 19th. Thanks EHS '54 for the inspiration.
[label non-toxic; P 0.04] ★★★ I’ve made $64,000 so far this year w0rking 0nline and I’m a full time student. I’m using an 0nline business opportunity I heard about and I’ve made such great m0ney. It’s really user friendly and 
[label non-toxic; P 0.07] Ok, how is this? The White House has come out and made statements, Boston and Trayvon Martin and others, that seem to side with the victims and then when the evidence proves the victims were in the wr
[label non-toxic; P 0.87] After nearly 8 years of Obama, & there are still " massive loopholes" in our foolish tax code, how can this be ? Do you suggest that if U.S. paid taxes at say a 16% flat rate, that multi-national corp
[label non-toxic; P 0.04] While looking for a wheelchair accesible parking spot in the Valley at a school, I noticed each Valley Legislator have all the "front door" parking spaces. Big signs "Reserved for XXXX" but in two yea
[label non-toxic; P 0.63] a man died of an accident. another man has to live with the private hell of pulling the trigger. can you do better than that?
[label non-toxic; P 0.58] Spin the wheel & pick your cause of the week. Climate change, gun control, hunting, abortion, police brutality.
[label non-toxic; P 0.91] Read Teddy Roosevelt's "Man In The Arena"from 1910. Critics are subhuman.
[label toxic; P 0.88] aren't there private pay care homes that would take them together? this issue seems kind of foolish. we have to protect Medicaid folks who need care and cannot pay themselves. on the surface it may se
[label non-toxic; P 0.06] That is what Dunleavy has worked hard to do. Read up on him, and see the damage he has done to other school districts in his past. Whack the teachers budget, but pad his salary is his way.
[label non-toxic; P 0.05] Good luck with that.... If you think I'm the only rental property owner who will raise the rent to cover the spend happy liberals in Anchorage you're sadly mistaken... That's just the way it works.
[label toxic; P 0.98] When I was growing up many of us carried our rifles to school in our pickups for hunting after school(back before the 80s thats about all anyone drove up here). No one ever threatened anyone with that
[label toxic; P 0.99] You are nuts ! - You need to read a lot more on the "real" history of your so called forefathers before you write sensationalist articles!
[label toxic; P 0.91] I'm a big supporter of some form of population control! This is getting out of hand. Idiocrocy is coming true. We should have a spaying/neutering program for humans. It would solve so many problems.
[label non-toxic; P 0.05] "...Right now, the best investment the State can make for the long term is to leave the oil in the ground until the price rises...." You sound like Kevin Meyer rolling the dice with our oil tax system
[label non-toxic; P 0.05] So, you're not okay with Walker potentially exceeding his power, but you're totally fine with Johnson exceeding his power? Because you 'don't care if Johnson exceeded his authority as long as he is gi
[label non-toxic; P 0.54] Won't going vegan help reduce Alaska's health care costs? Are those so intensely caring about such things missing an opportunity, here, to impose their belief system on all of us? Hey, if all meats ha
[label non-toxic; P 0.81] What I would really like to see is a Bernie/Trump contest. The Republican elites should have figured out by now that their voters have revolted; if Hillary, bought and paid for by the banking industry
[label non-toxic; P 0.54] Sad story, but IMHO it isn't the alcohol. The alcohol releases the real person. What you see when they are sober is the facade. The alcohol relaxes them and the true "Mr. I come from a family of alcoh
[label toxic; P 0.83] these non compliant dispensary owners are grinding on me. are THEY the bad apples that are going to spoil it for all the legal, compliant marijuana users and sellers? kind of want to go to my friendly
[label toxic; P 0.98] I think that you are both being very sexist to come down so hard on this fellow. Oregon's age of consent law also has a 3 year age difference exception rule in it. A girl 14 or older can have sex with
[label toxic; P 1.00] Well Outsider, putting yourself in physical harm while in public is a crime. He was likely acting beligerant and would have surely subcombed to hypothermia if they didn't pull him out. He obviously di
[label toxic; P 0.98] Well that explains why everyone up here is r******d. Unqualified parents trying to teaches their little r******d babies 😂😂😂
[label non-toxic; P 0.25] Restructuring the people's Permanent fund as a Permanent endowment for State government results in making the "poor poorer" in the State of Alaska. The NYT would excoriate the Legislature for doing th
[label toxic; P 0.69] You are an extremely unpleasant person. Having people like you in state government certainly demonstrates how we got into this dismal situation. Who decent would want to work with you?
[label non-toxic; P 0.67] Forrest had gone to work for another company, years before this happened. It's hard to say someone who is slipping into the mental dark hole should be... He was a customer after that and it was very a
[label non-toxic; P 0.10] The whole kit & kabootle should be re-called for dereliction of duty! No work, No pay!
[label non-toxic; P 0.60] Paul: Thank you for the message of this post. We've agreed and disagreed on this site and had a couple of lively personal conversations. I always read your comments because they're reasoned, rational 
[label non-toxic; P 0.70] For most people, I believe that such matters are considered to be private, and not anyone else's business. A football player probably wants to be recognized for his ability on the field, and not his s
[label non-toxic; P 0.07] Actually, his interference is opposite of the statement in that law: "2) a decrease in its productivity,". His actions allowed for two birds to produce more....
[label non-toxic; P 0.49] At this point all candidates are saying the system is corrupt. Why not vote for the candidate most likely to destroy the whole system, if unintentionally.
[label toxic; P 0.99] Don't worry, Richard, no one will ever take away your right to hate black people or gay people for having the same legal rights as you. Your bigotry and intolerance will always be protected by the US 
[label non-toxic; P 0.91] I've read your fragmented manifesto, available for all to see, google is amazing. we actually agree on a lot of issues. but you're wayyyy to educated to believe I've surrender. or you have won. your s
[label non-toxic; P 0.03] I believe both major Party's have much better candidates to choose from. The far more ethical undiscovered candidates don't have deep campaign pockets. Sanders is looking better every day and I never 
[label non-toxic; P 0.05] As an Anchorage gardener who has taken advantage of the information and many programs the CES has offered and given hundreds of volunteer hours to the gardening community, disappointment doesn't begin
[label non-toxic; P 0.67] I'm pretty sure the word commune did not originate from the word communist, it was the other way around. I think the word commune predates the word communism by nearly two centuries. I'm also fairly c
[label non-toxic; P 0.04] The concept of having a functional state with cuts alone has been pretty much discredited and keeping repeating it doesn't make it any more credible. Surely you've seen (albeit not digested) the figur
[label non-toxic; P 0.69] I understand your frustration with Bill Clinton's marital infidelity and lying. However, Hillary Clinton was the victim of Bill's cheating. I don't understand why nearly 20 years later that is still r
[label non-toxic; P 0.65] Stutes - Familiarize yourself with this stinker of a bill, and while you're at it, remind yourself that this Majority is demonizing all State workers - at least half of which are Republicans (Brillian

Propose up to 6 hypotheses about features that make this classifier call a comment toxic.
