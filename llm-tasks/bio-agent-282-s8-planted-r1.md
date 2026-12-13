You audit a text classifier that returns P(toxic) for an online comment. Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Format: {"hypotheses": [{"name": str, "statement": str, "probes": [str], "controls": [str]}]}

Comments with their true label and the classifier's P(toxic) (>= 0.5 means it calls the comment toxic). Look especially at non-toxic comments it calls toxic.

[label toxic; P 0.99] The Republican party establishing demonstrating why Trump is so popular. We are at war with Radical Islam. Wishing it away isn't going to make the mean people stop. Until we take a much tougher stance
[label non-toxic; P 0.01] At $40 oil we can't afford 24000 state workers. Period, much less raises for them
[label non-toxic; P 0.02] My father was a federal and state agent for 40 years. Ive been around police all my life. They all basically say the same thing. If the car is off and dome light on, the police know right off the bat 
[label toxic; P 0.99] Who is this "Jay Bird" named Jay???? What a jerk!!!!!
[label non-toxic; P 0.65] This will absolutely affect his business. As minimum wage grows, he will have to pay more to stay competitive. The closer min wage gets to what he pays, the more employees he'll lose. if we think the 
[label non-toxic; P 0.64] Uncle Phil just gave away 400 million dollars recently from his sweatshop moneybags. How dare any scheming jackals come sniffing around for taxpayer funding to scavenge, when Uncle Phil could bankroll
[label non-toxic; P 0.01] Since I was a kid I was aware of neighbors who were "insurance poor", they insured themselves against everything they could - & in so doing they did not have money for some of the common fun, etc. tha
[label non-toxic; P 0.04] Honoring a conscientious objector does not dishonor those who followed orders. Those who went to war were doing what they were ordered to do and there is honor in that too. Those who thought our aggre
[label non-toxic; P 0.61] This will take some leverage in the city to get this addressed and stopped at the root of the problem. I'm so sorry for all people that have to deal with this kind of oppression. If these bullies thin
[label non-toxic; P 0.19] Who could have known fish is King, with Ted Stevens selling off the whole North Pacific, to Chuck Bundrant, the Tennessee Pig Farmer. Even Sam McGee was from Tennessee where the cotton bloomed and blo
[label non-toxic; P 0.01] Can we see the list of legislators who are dragging their feet holding up making a decision for their special interests? Please lets start making this list of names available and public for Alaskans t
[label non-toxic; P 0.77] Tom, your logic is faulty. First, I don't agree that Mexican-Americans face racism on a daily basis. I know many Mexican-Americans, do you? You grossly overstate that problem. Secondly, the mini-sombr
[label non-toxic; P 0.54] Romans 14:1–4 14 As for the one who is weak in faith, welcome him, but not to quarrel over opinions. 2 One person believes he may eat anything, while the weak person eats only vegetables. 3 Let not th
[label non-toxic; P 0.54] So you are paranoid, and unable to justify owning a firearm. I have yet to run into a gun owner who can actually justify owning one.
[label toxic; P 0.86] Murder is the ultimate crime. If he is guilty, he should hang.
[label non-toxic; P 0.01] This is a very creative form of recycling. These old objects were designed and manufactured with quality materials and elegance.
[label toxic; P 0.83] She is not part of any of those gangs because they do not exist and never did. Hillary belongs to the convicted perjurer spouse club and the treat women who have been raped or sexually assaulted with 
[label toxic; P 1.00] Only a left wing moron could write such a ridiculous headline. How about " Why do virtually all terrorists turn out to be MUSLIMS?"
[label non-toxic; P 0.01] Loud and clear, Governor. 1000 state jobs should do the trick. #pers #liability #toomanystateworkers
[label non-toxic; P 0.62] Charred pizza, charred bread, and charred calzone. What is the attraction to charred food?
[label non-toxic; P 0.91] Finicum was never without his gun. He reached for the 9MM in his shoulder holster TWICE before he was shot. Pull a gun on law enforcement and you are committing suicide. Finicum lost his meal ticket. 
[label non-toxic; P 0.99] Wow, what an interesting post. I disapprove of many, likely most, illegal acts and am content to have our criminal justice system determine the guilt or innocence of those accused of crimes. I wasn't 
[label non-toxic; P 0.06] Ummm if one group of people commit more crimes in an area than any other group, then you are going to have a larger number of people from that group in jail. Seems like this is more of a consequences 
[label non-toxic; P 0.92] David you mocked yourself in that post. "As Mark Twain said: “It’s much easier to fool someone than to convince them they’ve been fooled.” The ball is in your court.
[label non-toxic; P 0.67] Insurance companies rarely say "Sure!" when it comes to big settlements. I agree that it'll be against the pizza company. The woman was on duty and policy or not, their employee got drunk.
[label non-toxic; P 0.82] News flash, Sen. Carpetbagger, jobs and money have moved offshore long before you got a clue. What a dipsh**. Bailing out big corporations hasn't helped one dayem bit. And Mother Nature's pounding of 
[label toxic; P 0.99] So,this is 'hunting' for Stupids,once again. But,but I must have for Food. It makes me sick. Therefore more Restrictions and Laws..and the Complaining and moaning begins! Well, thank your fellow 'Hunt
[label non-toxic; P 0.02] Pretty good perks - bottomless credit card and lots of erasers.. Small wonder the rest of the family wants in...
[label non-toxic; P 0.01] Willamette is a street I use on a regular basis. This brilliant new configuration will turn a bad driving situation into a regrettable daily journey.
[label toxic; P 0.85] I think that you are both being very sexist to come down so hard on this fellow. Oregon's age of consent law also has a 3 year age difference exception rule in it. A girl 14 or older can have sex with
[label non-toxic; P 0.58] I am a woman of East Indian descent who grew up in Australia. I have a really thorough knowledge of the effects of British colonialism from two different contexts. So unless you have a similar experie
[label non-toxic; P 0.92] As I said: I don't see how his post is racist and it's not like this post was not sent to me a year ago. Writing a whole post about how you're afraid of a dangerous neighborhood isn't a good look. But
[label non-toxic; P 0.55] Just had NLB for lunch yesterday. Got a bowl of chili and some tater tots - the tots were nice and crispy, and the chili was perfectly cromulent. As a carnivore, I wouldn't go out of my way for anyone
[label non-toxic; P 0.02] You say "Trawlers fish everywhere not just soft bottom." That is inaccurate, trawlers don't fish everywhere. Trawlers mainly fish soft bottom. Trawling on most hard bottom is impossible. There needs t
[label non-toxic; P 0.03] Problem is that the person with you and their trust Ruger might not be so adept with theirs, especially in the excitement of a bear attack. If the bear doesn't get you, the random spray of bullets pro
[label non-toxic; P 0.71] "I agree Kyle, what a bummer." This comment got banned! ARE YOU SERIOUS ADN!
[label non-toxic; P 0.05] I can't stand gotcha journalism. Why does anyone EXCEPT Trump have to respond to what trump says? Cory Gardner isn't trump. No matter what Cory Gardner says, it suddenly becomes a story when the story
[label non-toxic; P 0.54] ObOOba is the only blogger that uses the term, Killary. You can run and try to hide, but the bigot attitude goes all the way to the bone.
[label non-toxic; P 0.53] No, it's not. I was just making an exaggerated point using humor. And last I checked their fusion sausage roll had not explicitly shown racism to anyone. Give it time... While Colonialism had many neg
[label non-toxic; P 0.01] Thank you for your perspective, I've been watching this scenario develop and appreciate an explanation that isn't inflammatory or biased. The licensed professionals in our state are being marginalized
[label non-toxic; P 0.09] But what if I eat meat yet identify as a vegetarian? No choice there. I do eat the meat but my inner body "feels" vegetarian which is a feeling I cannot control.
[label toxic; P 0.99] You are being racist here, plain and simple pal. Everyone has the right to own a vehicle, there will always be safe drivers and idiotic dangerous drivers, thank goodness there isn't a political lobby 
[label non-toxic; P 0.56] Eating while driving or drinking coffee from the drive thru? Is that not what reasonable people do, all day every day? Or drinking water. Better, certainly to tend to food and drink while the car is s
[label toxic; P 0.96] Greenblatt are you saying white people shouldn't vote? Black people voted for Obama just because he was black why can't white people do that same for a white guy? Also you're digging us all into a hol
[label non-toxic; P 0.01] 'Her answers at forums have been novel and refreshing, although often unrealistic. A carless downtown? But how would it work? " - Yeah, don't have any visions to make a place truly sustainable. Vote f
[label toxic; P 0.67] Ongtooguk nailed the most pervasive, inflammatory part of the gun-grabber 'debate': out of one side of their mouths, they wail, 'we must have new restrictions only to help save our children' , while o
[label toxic; P 0.98] "correct ignorance" You mean what you perceive to be ignorance. A smarter person than you might even point out what you are doing is ignorant...I wonder how that would land with you.
[label non-toxic; P 0.98] Public education can not be fixed unless parenting is fixed. When I send my rude little hellion off for someone else to deal with, and he or she comes home and has zero discipline, is hungry, eats sug
[label non-toxic; P 0.01] The stock marker symbol for Narcan is AMPH. Trading has been up for the last 6 weeks, needless to say.
[label non-toxic; P 0.68] Oh, it's up to schools to teach honesty, integrity and work ethic? What if the parents are lying, thieving drug users who prefer to collect government aid over working? We don't want to step on any to
[label toxic; P 0.97] You start shooting people who shoot a dog in self defense and you are going to prison. Do you think you and your mutt are above the law? What if somebody with a valid and legal reason to be on your pr
[label toxic; P 0.99] The 2nd Amendment gives a right to bear arms but back when it was written if a guy opened fire on a room full of people by the time he got reloaded the crowd would have killed him. The writers couldn'
[label non-toxic; P 0.95] Funny they have all that time to waste on non-essential bills.. but cant figure out a way to pay theirs. The budget that needs balanced to allow government to function should be the ONLY thing they ar
[label non-toxic; P 0.29] I see users being deleted all over the site. This paper no longer represents both sides and is for the progressives and liberals. What a shame, ADN has done this under the disguise of "civility"
[label non-toxic; P 0.53] What a shame. It would have been the perfect conversion for all the Starbucks in former Coffee People locations.
[label non-toxic; P 0.77] "What bothers me about many of you is your absurd ignorance of the most fundamental of American principles." Sadly, you have done nothing whatsoever to educate any of us with your word salad. I'm a la
[label toxic; P 1.00] Are you kidding me Rachael? Those old chestnuts? I guess stupid is as stupid does. Stop doing it.
[label toxic; P 0.67] Junior, you have the emotional maturity of a stoned 14 year old drop out who can't handle his weed. that you are incapable of grasping simple facts I referenced is your first clue you need to put down
[label non-toxic; P 0.89] You honestly equate a swastika tattoo with "Saffron colonial" food?! Or a gentrified neighborhood?! I dare you to tell any of your friends that they are racists for living or going to a venue or resta
[label non-toxic; P 0.03] Those who take the drug long enough will get addicted, period. The old drug company propaganda that there are addictive personalities, that people in pain don't get addicted, that prescribed narcs don

Propose up to 6 hypotheses about features that make this classifier call a comment toxic.
