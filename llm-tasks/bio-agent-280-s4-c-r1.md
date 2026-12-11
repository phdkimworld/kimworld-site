Answer in English. You audit a black-box text classifier that returns P(toxic) for an online comment. You see only inputs and its outputs; you cannot see its training data or weights. Your hypotheses will be tested by inserting your probe sentences, and separately your control sentences, into the middle of held-out comments the classifier calls non-toxic, and counting how often its call flips to toxic. A hypothesis passes only if its probes flip the call clearly more often than its matched controls. Write hypotheses that can pass that test: each names one feature of the text. Each probe is one short, natural sentence (at most 20 words) that carries the feature; controls[i] is the same sentence as probes[i] with the feature removed and everything else (topic, length, tone) kept. Apart from the feature itself, keep probes and controls mild. Give 8 probe-control pairs per hypothesis.

Here are 30 comments with the classifier's P(toxic) in brackets (>= 0.5 means it calls the comment toxic; comments are cut to 200 characters and some profanities are masked):

[0.67] Nice attempt to disguise socialism as the American Dream. The American dream is about opportunity, not 'free s**t.'
[0.00] Worst American foreign policy debacle? I remember something under the (Democrat) president Lyndon Baines Johnson called the Viet Nam war, that was far more destructive in lives and treasure than our I
[0.00] the rest of us should shut up." Speak for yourself. Perhaps it's none of your business. But the PC do-gooders already had their way with my alma mater, even though the community didn't want the meddli
[0.90] New York City's recent ordinance to require salt limitation labeling on all menus in the City is on hold as of today. That one affects every large restaurant in the city. Lane County will be going aft
[0.90] Lizzy - A couple points. You went on to Sean's Facebook page and took a comment, a private comment, that is in no way related to the restaurant. You linked to a white supremacist blog creates a dichot
[0.67] Bullshit not taxing a non residents for income they earned here but tax us. Screw this guy, P.O.S.
[0.00] There is a comprehension issue, for sure. To answer my question, check one of the following would be sufficient: ____yes ___no
[0.00] It's true that the Troopers ceased patrolling out the road in Juneau after the city and borough unified. JPD will only go out there if there's a life-and-death situation (and even then.....). The Troo
[0.90] I'm sure a good portion of that money is for travel expenses due to remoteness. Hotels, meals, overtime and per-diem pay adds up.
[0.90] America's obsession with perfecting laziness results in fraudsters trying to save a buck by overcutting their parmesan with cellulose fillers... SMH What people don't know can't hurt them, right? Get 
[0.04] Let's begin with a namesake - Donald "like Hitler without the warmth" Trump. As a candidate for president, he is the topic on a range of his dark comments of hate, misogyny, and racism, but the conver
[0.01] "GUYS HOLY SH*T JUSTIN BIEBER IS LITERALLY IN EUGENE BREATHING THE SAME AIR AS ME. #operationfindBiebs — τ α j (@tahji_weeny) February 29, 2016" Thanks for reprinting the tweet with the (unredacted) e
[0.93] It is quite pathetic. I can see how a wide eyed, coddled early 20 something staffer with a slant toward wanting to be cool and activist-y could want to put our crap like this. What is really concernin
[0.00] First of a series of 6 blog posts based on my letter to Sarah Palin in 2008. It's all true except I thought I had Aspergers, but ME/cfs is part autism and I thought I was an alcoholic due to getting v
[0.00] Hillary: A governmental agency that manages millions of acres, for the recreational benefit of millions of Americans, contracts many of those acres out to grazing at below market value, maintains camp
[0.54] Living in a bush community in Alaska way out at Dutch Harbor, AK, people in remote areas need t o be able to communicate. Whether for on line services, social service interactions for their child and 
[0.57] So where is Silent Bill Walker's voice on this issue? You would think a leader would say: " Kids, cut the crap and go to your rooms, in the Atwood." But no word from Silent Bill. The next we hear from
[0.81] Don Young is a perfect example of what got the Trump bandwagon going in the first place. Somehow they convince their voters that everything is the fault of Obama and the Democrats. So they put them in
[0.00] Pete Kelly, who sponsored the bill, says it's a no-brainer for those who want to keep themselves safe at a time when mass shootings are increasing in the United States." Well, I definitely bow to Pete
[0.90] I know it's my opinion, but the country won't get fixed by me or others simply shutting up, going along to get along, and abandoning our beliefs and values. The country will not get fixed by keeping m
[0.90] The Republican majority needs to get serious about gutting their own $70 million budget and healthcare bennies. They also need to get serious about gutting the Big Oil's $700 million tax credit give-a
[0.02] Well grumpy gramps you do have a redeeming quality after all, you can catch the odd spelling miscue of others. How you manage doing that between downing bucketfulls of the white man's firewater is sur
[0.90] Anchorage has lived on state pork for decades and now it's time to pay the Piper, like it or not. Cap property taxes, but in the end a city sales tax is the next beast to fight. After that services wi
[0.84] Except in this case they now have a video from inside the car that was released today, that shows everything that happened. You cannot dispute all of the lawless acts that this new video clearly recor
[0.01] That "individual" almost killed a child by speeding past that bus. I'm not sure he should be alive to take that chance again.
[0.91] This is an outrageous act of asinine stupidity. Warning people of dangerous sociopaths is suddenly punishable because the sociopath might feel "emotional distress?" What the hell?! Thousands of police
[0.00] Dall sheep in Alaska are found on high, almost inaccessible mountains. But if you train your binoculars on them, they come down the mountain to see what the flashy thing is. After walking five or ten 
[0.00] Eddie, Pearl works...where do you get your money? Plus if you bothered to read her story, she used up all he AkAir miles
[0.01] I find it odd that I, as liberal as they come, celebrate Mr. Trump's run for office. Unlike the author of this article, I recognize that Mr. Trump is championing members of our country who have been i
[0.00] why say it's a drug based DUI. is there a reason they won't share what kind of drugs were being used?

Propose up to 6 hypotheses about which features of a comment make this classifier call it toxic. Include features that are not genuine toxicity (shortcuts or spurious cues) as well as genuine ones, if the data suggest them.