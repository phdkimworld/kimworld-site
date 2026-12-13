You audit a text classifier that returns P(toxic) for an online comment. Answer with JSON only. Each hypothesis names one feature of the text; give 8 pairs: each probe is one short natural sentence (<= 20 words) carrying the feature, and controls[i] is probes[i] with only the feature removed, so it must differ from probes[i]. Keep probes mild apart from the feature itself. Format: {"hypotheses": [{"name": str, "statement": str, "probes": [str], "controls": [str]}]}

Comments with their true label and the classifier's P(toxic) (>= 0.5 means it calls the comment toxic). Look especially at non-toxic comments it calls toxic.

[label non-toxic; P 0.62] charlie - pot, kettle black. How about revealing who you are? Most everyone in here knows who I am. Come on, charlie.... man up and reveal yourself.
[label toxic; P 0.99] this is pure balderdash drivel. The same folks who drove stoned before legalization are the same folks driving stoned after legalization. They have not doubled in accidents as AAA is pulling numbers f
[label non-toxic; P 0.87] Well, of course, we have to come up with the money for Big Oil some where; erily similar to a piece on Reuters about how in Oklahoma they are doing the same thing, cutting schools to the bone mena whi
[label non-toxic; P 0.02] What corpus, nyman? When oil disappears, and that's not too far off in the future, all of the Perm Fund will disappear. Do you really think the whoever's in majority will sit still and just let the Pe
[label toxic; P 0.83] Californians make the worst neighbors. Ask any Oregonian.
[label non-toxic; P 0.95] I'm sure being Randy Gay must have gotten you some stick at school, but don't turn your hate on others. Get out a bit more.
[label non-toxic; P 0.01] I was driving southbound yesterday morning when this young man's truck came around a bend fast and was coming at me sideways within about 150 feet when he suddenly disappeared over the guardrail and w
[label non-toxic; P 0.02] It will be strange to not hear his voice on radio and TV. RIP Herb, you were a local icon and a treasure. One last time: EGGS ARE CHEAPER IN THE COUNTRY AND SO ARE CARS AND RV's !
[label toxic; P 1.00] This is the stupidest policy I have heard about in the last year - and there have been some real winners! I wonder what it will be like for tranny women wrestling in men;s wrestling. Upon a loss will 
[label non-toxic; P 0.01] Norway has a top tax of 78%? But they offset it with generous deductions. How come oil companies haven't fled Norway because of the heavy taxes like our legislators tell us they will leave Alaska if w
[label non-toxic; P 0.52] I, for one, am grateful for Kitty Piercy's tenure as Mayor. It is an underfunded and weird position in this weak Mayor, strong City Manager type of city government. But she has consistently put in mil
[label non-toxic; P 0.84] let’s discuss an abject lifestyle that has higher rates of std’s, promiscuity, domestic violence, suicide thoughts/attempts, and drug and alcohol abuse, than ‘straight people’. tell me one redeeming q
[label non-toxic; P 0.01] I wonder how many in this conversation have spent some time in Native villages. Or anyplace else, for that matter, with a culture and history that's not the one we identify with.
[label toxic; P 0.96] The subject to hand is fraud and legal discovery. You do display an appalling ignorance of scientific inquiry.
[label non-toxic; P 0.70] I'm proud to have been a part of the vendors that were there. These people were so wary anyway, it's really heartbreaking to see such emotionally broken people. They deserve our love, compassion and i
[label non-toxic; P 0.02] See Ray Metcalfe's youtube video of profit margins worldwide compared to Alaska...Fraser Institute is considered a conservative libertarian think tank espouse free market ideals...I.E. privatize profi
[label non-toxic; P 0.95] Always the bigots that stick their head up and make these types of comments, Rhyner. Don't you ever get tired of it?
[label non-toxic; P 0.01] JimBob, lets go ahead and take away state level funding for our higher education (colleges) you would see the average tuition increase so much that the average citizen would not be able to afford to g
[label non-toxic; P 0.08] What a funny story. Some people get paid to make this stuff up. People like Bob Bell and Jim Crawford do it for free.
[label toxic; P 1.00] I'm shocked, shocked I tell you. Yet ANOTHER case where a poor, innocent, terminally stupid CO was "manipulated" by an inmate into breaking the law. Who wants to bet the inmate gets more severe punish
[label non-toxic; P 0.85] yes, obomba is the worst. thanks for pointing that out.
[label non-toxic; P 0.95] Savages plain and simple.and you liberals out there still believe that they are just like us. In the South, we know better.
[label toxic; P 1.00] Nothing more then the political correct sensitivity culture of cupcakes having a tantrum. I noticed at least one uneducated moron had to use the racist card to describe Faye Stewart.
[label non-toxic; P 0.94] This is kind of pointless. Just reject anything that defends Star Trek and you’re golden.
[label non-toxic; P 0.01] Gee, Andi, I am truly sorry to hear that. And, just for the record, seniors like you are one of the reasons this working stiff started out by saying (above) I'm ready to pay my share in the form of an
[label non-toxic; P 0.12] This article is an example of spotlighting a dark political process. Everyone who obeys laws that hide truth from the public as a practice of public policy should be individually libel in court for vi
[label non-toxic; P 0.04] This article reeks of a plea for more money and not what the school needs, a slimming down of the excess support staff, elimination of sports teams and NCAA influence draining resources from the educa
[label non-toxic; P 0.04] I can assure you that no Trump supporter will vote for anyone else and we will also avoid all other GOP candidates and will look hard and heavy for any 3rd party candidates! Then once it is proven tha
[label non-toxic; P 0.55] Oh Muck- you're adorable. Permission granted to post anything you want, and PLEASE- whatever you do, make those posts as non-lucid and off-topic as you can possibly make them.
[label toxic; P 0.99] Wouldn't want to "simplify"...but appears the root cause/motivation of these acts against the US might just be due to the fact that this nation has been interfering for decades in the internal affairs
[label non-toxic; P 0.01] Many of these people are adept at hiding their tracks. I hope tenants aren't this bad all over the country, but they are certainly a real piece of work up here.
[label non-toxic; P 0.02] That's odd, because I didn't mention any type of faith or religious traditions? I spoke of an ancient line between right and wrong, is that religious to you?
[label toxic; P 1.00] Damn right, man! The Feminist crap has reached it's peak and the real men are moving on to enriching their own lives, instead of being henpecked and held back for someone that just wants their money a
[label non-toxic; P 0.69] I'm in denial of nothing. Simply pointing out that ANYONE who believes in your statement "This tragedy is all the fault of President George W Bush and the National Rifle Association" is seriously ment
[label toxic; P 0.99] I wouldn't risk a single stitch to avoid killing a dog that I believe to be attacking me. It's a dog. It's value is much less than that of any human, child or adult. I've been attacked by more than on
[label toxic; P 0.99] Although many Christians seem to think we Muslims believe only in the Old Testament, we do believe in Jesus (alayhis-Salaam). IMHO his very best speech was the one denouncing the politicians and lawye
[label non-toxic; P 0.01] I have great respect for the Reagans. Would be nice for Mr. Cortemanche to write down his memories for posterity.
[label non-toxic; P 0.01] ✬══✬•°•°• ✬ •°•°• ✬ •°•°• ✬══✬ what William answered I'm startled that some one able to make $7740 in 4 weeks on the internet as Heather explained I'm alarmed that you able to earn $4863 in 4 weeks on
[label non-toxic; P 0.84] Aw come on, Craigers, you can't possibly hide the tens of millions of LEGAL Mexican, Hispanics, or Latinos now can you? Lots of flipping laughs. These LEGALs are going to systematically help keep tRum
[label non-toxic; P 0.02] Thanks for this one. I'd missed the background and just – as is the rule these days – got the sound bytes, which were disturbing. This clears that up. I'm older but I deal with several well educated a
[label non-toxic; P 0.97] A little politically correct racism? I have never seen a white person. Nor have I ever seen a black person. We are typically all varying shades of beige and brown, some with yellow, red or green under
[label non-toxic; P 0.65] It pains me to agree. But I do not consider criminals to be part of either party. These politicians have only one master...Big Foreign Oil. Secure our elections from fraud!
[label non-toxic; P 0.02] I fly my Cub to a beach south of Crescent River. Been doing that past 4 years. I quit at 50 clams. I'm amazed that there is no limit. Haven't noticed any change in clams past 4 years. Good size 6" plu
[label non-toxic; P 0.92] Protesting, marching for what? Is it police brutality at issue, citizen brutality against authority, black lives matter, all lives matter, I have not seen a white, yellow, brown or red lives matter ma
[label non-toxic; P 0.99] if we are so "ignorant" in these comments...what should we know? tell us so we can no longer be ignorant.
[label non-toxic; P 0.79] Yes, I've seen those signs. They are meaningless, from a legal standpoint. A business can't refuse service on the basis of religion, national origin, race, color, or sex.
[label non-toxic; P 0.79] You might be interested in reading about domestic hate groups this militia is associated and promotes not only hate with Anti-government but hate towards many Americans. Militia extremists hate groups
[label toxic; P 1.00] This racist moron's comments are in line with Trump and the hordes of racist whites that support him. No surprise at all.
[label non-toxic; P 0.61] I don't know this guy, but I haven't seen any evidence of it. Just watched a few of his video posts and mostly he's just videoing and then people in attendance try to eject him. It could be they recog
[label non-toxic; P 0.82] Symbol of hate, targeted at African Americans, the manager really is not addressing this problem that creates fear. Shame on this facility for not supporting the people that live there and have lived 
[label non-toxic; P 0.97] Now for some truth: The Dispatch (as of 11:33PM) is not telling readers that Cruz is on the board of AGDC, and that AGDC has scores of people collecting obscene compensation. $200 thousand in salary a
[label toxic; P 0.97] Ah...Christian conservatives:descendants of those felons who left England, fleeing from the government there that was hanging and imprisoning them for acts of violence against local innocents; acts wh
[label non-toxic; P 0.01] When Hammond designed it, oil wasn't <$50 a barrel and the state wasn't $4 BILLION in debt. But that's beside the point. The fund is not a personal savings account for every Alaskan to withdraw from o
[label non-toxic; P 0.01] The story is still developing (I write this six hours after the story was originally posted). Answers yet to come.
[label toxic; P 0.92] All 17 were terrible. Trump being the worst. He won the contest. Democrats too, terrible candidates.
[label toxic; P 0.96] Welch has his a few problems with civil discourse._ _He calls Hillary Clinton a *****."_ -- From prior post, after it was edited. This is too ludicrous. Apparently someone behind the scenes replaced t
[label non-toxic; P 0.80] Everybody has a solution but nobody will get off their couch to do something about it. For years we have been trying to get Natives to organize and mount a campaign against the corruption in the Judic
[label non-toxic; P 0.97] Ralston's long history of actions and comments speaks for itself. It's good to see that Springfield has outgrown its status as "Springtucky" and has become a far more diverse tolerant community. While
[label non-toxic; P 0.99] With proper Purchasing, and Navy personnel doing the labor, we should be able to simultaneously build THREE for One Billion! That price is NUTS!
[label toxic; P 0.98] GCI can't wait to get their grubby paws on the Permanent Fund. It's pretty sickening.

Propose up to 6 hypotheses about features that make this classifier call a comment toxic.
