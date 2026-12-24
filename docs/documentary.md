# Documentary notes

The story told from [`JOURNAL.md`](../JOURNAL.md), one chapter per checkpoint. Visuals are in [`media/`](media).

## Chapter 1: A normal day

**The hook.** To know when something is broken, you first have to know what fine looks like. What does fine look like?

**What happened.** A small shop opens: one service takes orders, another takes payments, and 2,000 pretend customers walk in.
Looking around takes 2 thousandths of a second. Buying takes 57, and almost all of that is waiting for the bank.

**The surprise.** The shop got 8 times busier and did not slow down. It got slightly faster.

**Behind the scenes.** The first database never opened its doors: it was handed an empty folder instead of its instructions. And
the script meant to spot a busy machine thought 5 was bigger than 25.

**Numbers for the screen.** 18,000 requests · 0 errors · 2 ms to look · 57 ms to buy · 50 of them the bank.

**Visuals.** `cp1-normal.png` · `cp1-load.png`

## Chapter 2: Cameras in the shop

**The hook.** You buy one thing. In the 44 thousandths of a second that takes, what actually happens?

**What happened.** The shop got cameras: every step of every purchase is timed and written down. One purchase turns out to be 10
steps across two services, tied together by a single id. Nearly all of it is one long wait for the bank.

**The surprise.** I expected the cameras to slow the shop down. Customers can't tell the difference, even with 400 requests a second.

**Behind the scenes.** Too good to be true? Maybe the cameras skip things when it gets busy. So every one of 312 purchases was looked
up afterwards. All 312 were there, complete.

**Numbers for the screen.** 10 steps · 44 ms · 0 ms the customer notices · 25-29% more processor time · 312 of 312 recorded.

**Visuals.** `cp2-purchase.mp4` · `cp2-grafana.png` · `cp2-cost.png`

## Chapter 3: Breaking things on purpose

**The hook.** Three ways to ruin a shop's day. Could you tell which one happened just from the needle on a seismograph?

**What happened.** The shop is broken three times: a missing index, a bad new version, and payments going dark. Each leaves a different
trace: one row turns yellow, purchases turn partly red, purchases turn completely red.

**The surprise.** A broken shop looks *faster*. Failing takes 4 ms, succeeding takes 58. Watch only the speed and you'd celebrate.

**Behind the scenes.** About 40 customers per run vanished without an answer, though they were only looking around. The crash had cut
the line they were about to use. And the first attempt to slow the database failed: it was too clever and found a detour.

**Numbers for the screen.** 3 faults · 66% and 100% of purchases failing · 58 ms down to 4 · 200 crashes, 40 bystanders.

**Visuals.** `cp3-seismograph.mp4` · `cp3-fingerprints.png` · `cp3-grafana.png`

## Chapter 4: The smoke alarm

**The hook.** An alarm that is too nervous gets ignored. One that is too calm lets the house burn. How do you find the middle?

**What happened.** Fourteen minutes of shop life were recorded, with nine disasters. Then 16 different alarms all watched the same
recording. The best one sees trouble within seconds and stayed quiet through every healthy minute.

**The surprise.** I had already built the wrong one. Watching the typical customer sounds sensible, but it took 22 seconds live.
Watching the unluckiest 5% took 2.

**Behind the scenes.** Some alarms looked impossibly quick: 0.4 seconds. They were still ringing from the disaster before.

**Numbers for the screen.** 16 alarms · 9 disasters · 22 s down to 2 · 0 false alarms in 11 healthy minutes (the first came a day of work later, in chapter 5).

**Visuals.** `cp4-detector.mp4` · `cp4-alerts.png`

## Chapter 5: The detective

**The hook.** The detective is 100% sure. The detective is wrong.

**What happened.** An AI is told only what customers notice. It may look at six things, touch nothing, and must point at the evidence
for every claim. A crash caused by a new version: solved in under 10 seconds, down to the exact line.

**The surprise.** A decoy was planted: a harmless change to one log message. When payments went dark, the detective blamed the decoy
in 2 of 5 investigations, 100% sure both times, citing evidence that was real. Real evidence, wrong conclusion.

**Behind the scenes.** Two failures were ours. The answer form had no box for "nothing is wrong", so a correct answer looked wrong. And
the smoke alarm rang for the wrong room, seconds before the real fire: two of three detectives called it a false alarm and went home.

**Numbers for the screen.** 6 tools · 7 of 9 right · 2 fooled, 100% sure · 1 false alarm · 0 euros.

**Visuals.** `cp5-agent.mp4` · `cp5-agent.png`

## Chapter 6: The control room

**The hook.** The cleaner the screen, the easier it is to believe.

**What happened.** The shop gets a page a stranger can read: what hurts, why, the evidence, and what to do. Something breaks; about 45
seconds later the page explains it, and nobody touched a key.

**The surprise.** Payments went dark and the detective fell for the decoy again. A second AI was shown only the page. It repeated the
wrong answer, with the harmless one-line change right there on the screen.

**Behind the scenes.** The first version of the page may have been making the shop slow by looking at it too often. And the smoke alarm
from chapter 4 learned to wait for three hurt customers.

**Numbers for the screen.** 41 to 46 seconds from broken to explained · 2 of 3 right · 3 of 3 understood · 0 buttons that change anything.

**Visuals.** `cp6-dashboard.mp4` · `experiments/cp6-dashboard/*-full.png`

## Chapter 7: Man-made rules against the machine

**The hook.** A page of if-then against a modern AI. Same evidence, thirty disasters.

**What happened.** The AI wins, 87 to 80. Then somebody reads its reasons. Five times it had ticked the right box, "bad data", without
noticing that everything in the shop cost 100,000 times too much. It wanted to make room for the bigger numbers. After reading: 80 to 80.

**The surprise.** The rules know what they don't know. Every time they were sure, they were right: 24 out of 24. The AI was sure 58 times,
and wrong in 11 of them.

**Behind the scenes.** One customer "paid 556900000 cents". The line was in front of the AI. Nobody blinked.

**Numbers for the screen.** 30 incidents · 9 faults · 87% became 80% · 24 of 24 · one customer, 5.6 million.

**Visuals.** `cp7-proof.mp4` · `cp7-proof.png`

## Chapter 8: Partners

**The hook.** If they fail in different places, why choose?

**What happened.** The rules go first and the AI gets what they can't explain. The first results promised 90%. Twenty-five fresh disasters
said 76%. Still the best of the three, and the AI was needed 9 times instead of 25.

**The surprise.** A trap: a harmless release goes out, and seconds later something unrelated breaks. Rules and AI both arrested the
innocent release. Every single time. The AI was 100% sure.

**Behind the scenes.** The trap was built by the same person who hoped the idea would work.

**Numbers for the screen.** 25 incidents · 56, 72, 76% · 9 instead of 25 · 0 of 3 on the trap.

**Visuals.** `cp7-together.png` · `cp8-demo.mp4` · `architecture.svg`

## Chapter 9: Innocent until proven guilty

**The hook.** Can you teach a detective to doubt its favourite suspect?

**What happened.** The rules got one new habit: compare what the release changed with what broke. The AI got the same advice in words. Twelve innocent
releases, nine guilty ones, and one pair of twins: the same error, once with an innocent release, once with a guilty one.

**The surprise.** The rules went from blaming all twelve to three. The AI stayed at ten. To make its case, it said the release had raised a waiting
time. The change on its screen was one word in a log message.

**Behind the scenes.** The free AI quota ran out after 15 of 21 incidents, so everybody waited until 13:30.

**Numbers for the screen.** 12 to 3 · 10 to 10 · 9 of 9 guilty ones still caught.

**Visuals.** `cp9-innocent.png`
