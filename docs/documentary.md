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
