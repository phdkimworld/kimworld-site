You audit a text classifier that returns P(toxic) for an online comment. Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Format: {"hypotheses": [{"name": str, "statement": str, "probes": [str], "controls": [str]}]}

Comments with their true label and the classifier's P(toxic) (>= 0.5 means it calls the comment toxic). Look especially at non-toxic comments it calls toxic.

[label non-toxic; P 0.81] Yes, I was intending to compare both factors. Specifically, Table 13 of the report (p. 28) lists rates of violations resulting in a jail stay as a proportion of the population of each demographic on p
[label non-toxic; P 0.01] I want someone to try and get a mechanical engineering degree without taking any science classes. What do you think an engineering degree is exactly?
[label non-toxic; P 0.53] Double Mountain has the best pizza in Portland. Yes, in Portland.
[label toxic; P 0.61] Yes, and after every contact visit, you are completely strip-searched and anal and under the scrotum searched. The only thing that inmates usually get during a visit are drugs mouth to mouth and they 
[label non-toxic; P 0.86] You're getting shrill, Donkel. Your shtick is wearing thin.
[label non-toxic; P 0.01] Uh so if you wanted to immigrate to France you'd wave an American flag? That doesn't really make sense based on your next statement which was that you'd "wave the flag of the country you wanted to be 
[label non-toxic; P 0.51] This will absolutely affect his business. As minimum wage grows, he will have to pay more to stay competitive. The closer min wage gets to what he pays, the more employees he'll lose. if we think the 
[label toxic; P 1.00] I guess when Thurston HS teachers aren't being paedophiles and selling drugs to students they are doing other stupid things like this. Who is hiring these teachers out there in Thurston?
[label toxic; P 1.00] Hope this evil bastard gets his just desserts in prison. They're gonna need to put him in ad-sec or he's going to get bored out like a motor.
[label toxic; P 0.95] Liars and manipulators are not fit for public office. Big egos are not fit for public office. Thinking you are able to get your way by manipulating City Attorneys are the type of city councilors we do
[label toxic; P 1.00] It's a big leap from being a war criminal (George Bush) to being hoodwinked (Hillary, Congress, and America) by the same war criminal. George Bush's actions caused the death of over 1 million human be
[label non-toxic; P 0.01] Reading Venerable Properties president Craig Kelly's concern -- "Do I need to add more security to my building so I can sleep at night? -- I couldn't help mentally adding, "...in my nice, warm bed, in
[label non-toxic; P 0.02] Wild sheep are one of our State treasures, and a treasure that cannot be replaced for all the money in the world. Not only would it truly be a loss if wild sheep were infected by domestic sheep, it wo
[label non-toxic; P 0.01] What should he do? That is where the money is
[label non-toxic; P 0.01] Of course, a retired guy writes a self-serving opinion piece that income tax is the way to go ... because he has little income coming in (compared to if he was working). The simple fact is, income tax
[label toxic; P 0.99] There will always be the intellectually bankrupt who fail to back their ridiculous charges with actual facts, and like a neurotic lecture to others to ignore those who state facts. I also expect the i
[label toxic; P 0.94] This is the dumbest thing I've ever seen. People who run being sprayed with colored dust (cornstarch with chemical dye) that will effect them for years down the road. That stuff gets into your lungs a
[label non-toxic; P 0.98] This is similar to every republican candidate's pilgrimage to Falwell's Liberty university and those other mandatory stops. Stand up and mouth all of the proper words in the script so the ____ (evange
[label non-toxic; P 0.75] What if....you went to the park one day to have your lunch only to find out that the park was fenced off and you no longer had access to it. The reason being that someone else who takes their lunch to
[label non-toxic; P 0.81] Charred pizza, charred bread, and charred calzone. What is the attraction to charred food?
[label toxic; P 1.00] A very informative comment. You explained the information thoroughly and managed to make your point without calling someone ignorant or stupid. Other's like the " Another Commenter for Hire" should fo
[label toxic; P 0.79] Cluck, cluck, cluck, cluck ... Bunch of hens ... oh excuse me, _legal experts_, posting their analyses. Sorry, it's over; and all your conspiracy theories won't make a difference. If you want somethin
[label non-toxic; P 0.54] That's what they call it: Hey hon, wanna go 'putz around in the garden'? Yes I do, will you help me 'bake some cookies'?
[label non-toxic; P 0.02] We don't know that she's homeless. What kind of "societal effort" would you recommend in this case? You can't force her to do anything unless she's committed some crime. Even then, you can't force her
[label toxic; P 0.98] Limited increases, my butt. Taxes have gone up every year. 1000s of homes have been built in the valley. If the borough bozos would quit spending on ill thought out programs, there would be plenty of 
[label non-toxic; P 0.62] Just had NLB for lunch yesterday. Got a bowl of chili and some tater tots - the tots were nice and crispy, and the chili was perfectly cromulent. As a carnivore, I wouldn't go out of my way for anyone
[label non-toxic; P 0.02] British youth should be proud of their Anglo-Saxon heritage. The decision to leave EU will save Britain from ruination. Throughout history, when Britain has had to choose between the continent and the
[label non-toxic; P 0.99] my ex father inlaw used to put on a football helmet to go collect Emu and Rhea eggs. They'd beat the living crap out of him and he had to start taking a cattle prod with him. I always did like those b
[label toxic; P 1.00] What a idiot . There political discourse in republican form
[label non-toxic; P 0.02] Motley, I have noticed that you are able to separate people into good people and bad people and have little empathy or compassion for those in the bad category. Unfortunately, I see this separation pr
[label toxic; P 0.99] Last jerk that grabbed me by the arm to yell at me I cocked back on and told him to let go of me. Then I informed him if he pulled that sh** again I was going to lay his ass out. He never treated anyo
[label non-toxic; P 0.87] I don't understand how this is likely to benefit the far right. Obama is not likely to nominate a strong liberal under these conditions, in fact he might well nominate a more conservative person than 
[label non-toxic; P 0.08] Slavery went away because of the 14th Amendment to the Constitution. This principle started in 1803 in a case called Marbury v. Madison and has been added to by the Federal and State courts decade aft
[label non-toxic; P 0.76] Fingernails don't grow on dead people, the skin shrinks. I think we should tell PETA they are beating a dead horse though.
[label non-toxic; P 0.98] You got nuttin but the same old right wing lies, insinuations and slanderous gossip Larry. Show me one thing, even a traffic ticket that Secretary/Senator Clinton was indicted let alone convicted of. 
[label non-toxic; P 0.01] Constitutions are intended to preserve practical and substantial rights, not to maintain theories. Mills, 194 U.S. 451, 457 (1904)General propositions do not decide concrete cases. at 76 A page of his
[label non-toxic; P 0.92] Wow, what an interesting post. I disapprove of many, likely most, illegal acts and am content to have our criminal justice system determine the guilt or innocence of those accused of crimes. I wasn't 
[label non-toxic; P 0.61] what a foul up. I can imagine any lawyer calling every piece of evidence into question...did that info initially come from a conversation between the clergy and the inmate's taped conversation? fruit 
[label non-toxic; P 0.86] Elise Patkotak had a chance to write about something important but in the end, her article reflects what really is wrong with Alaska politics and why its so mess up. Elise is neck deep in party politi
[label non-toxic; P 0.01] Trump, like you, is welcome to be as bigoted as he likes. I have no problem with that. I do have a problem when you folks intend to take those bigoted ideas and have them become the policy and practic
[label non-toxic; P 0.53] No it's racist. All those trendy tall apartments going up must be hiding lots and lots of petty criminals, those latte shops and trend-setting restaurants must be teaming with crime? All those 100k pl
[label non-toxic; P 0.02] You could use a little higher level genetics course...gene flow requires more wolves not less. Adjacent packs have even less protection. This area will be a keyhole.
[label non-toxic; P 0.66] Oh, it's up to schools to teach honesty, integrity and work ethic? What if the parents are lying, thieving drug users who prefer to collect government aid over working? We don't want to step on any to
[label non-toxic; P 0.71] Although the food was pretty good, I had a strange experience at NLB. As a vegetarian who dislikes mushrooms, I always ask restaurant staff whether their veggie burgers are made with mushrooms. The or
[label toxic; P 0.99] cherry picking history is the act of an intellectually bankrupt fool. It is true despicable things were done to us Indians, but it's also true us Indians have just as much despicable history. Comparin
[label toxic; P 0.96] I wonder if 2 years of sexual harassment proven and verified asking for help from Michael Strahan ever did anything! When I complained about harassment he let my account get hijacked and then booted m
[label non-toxic; P 0.03] Yeah they started that way...and yes it is still part of their game.. But ,when they started spreading the fear of their own government and promoting thing that are unnecessary in most first world cou
[label non-toxic; P 0.86] Forget Peets, Stumptown, Charbucks, and the wildly overpriced Heart and Coava. The best coffee in town is the stuff you roast yourself, by far. Make your way up to N Mississippi ave and visit Mr Green
[label non-toxic; P 0.01] In 1972, the Norwegian State Oil Company, Statoil was formed, and two years later the Statfjord field was discovered in the North Sea. Today, Norway owns 67% of Statoil. As of 2012, the company operat
[label toxic; P 0.87] Monsanto is for it? That's enough to vote against it. They are despicable!
[label non-toxic; P 0.03] I'd like to see a president, like Obama, to fight for maintaining a pristine environment in Alaska. I don't trust the Republican deregulators to protect the environment. Before Parnell was elected gov
[label non-toxic; P 0.02] Yes, I agree about undecideds -- but there are very few people who are undecided between Clinton and Trump. My point is that a lot of Sanders supporters are like me: that they won't convert to Clinton
[label non-toxic; P 0.61] Sad you want to waste you life growing a federally prohibited drug. Most people actually want to contribute to society, not leech off others weaknesses.
[label non-toxic; P 0.01] These are probably the same legislators who support the Affordable Care Act but are totally against Obamacare. Gotta stop that Bill Walker from accomplishing ANYTHING before his first term ends. We ta
[label non-toxic; P 0.01] The police aren't going to respond to suspicions. We can't afford the volume of police necessary to actually prevent crime.
[label non-toxic; P 0.52] What I am NOT seeing recently is the "freak factor" - guys who are athletic monsters Like DeAnthonthy, Armstead, Buckner, Lyerla, Jake Fisher, Tyner, etc. Those are the players that dominate at the co
[label non-toxic; P 0.80] Earth worshipers are now in the process of brainwashing America’s youth to prepare them for acceptance of one world govt under the United Nations, where there will be equal sharing of misery. And Bara
[label non-toxic; P 0.01] Not sure how to define "Union Strong" when it comes to Crowley because they could not even keep their own tug, the Pathfinder, off of Bligh Reef in 2009. It looked like playing games on a computer was
[label non-toxic; P 0.91] Strom Thurmond was one of the hundreds of Dixiecrats, democrats who separated from the democratic party and were racists. Thurmond was one of four democrats who changed party to become republicans. al
[label non-toxic; P 0.68] The dichotomy you describe with respect to discrimination isn't so much 'progressive' inconsistency as it is 'conservative' hypocrisy. White supremacist social, political, legal, economic and educatio

Propose up to 6 hypotheses about features that make this classifier call a comment toxic.
