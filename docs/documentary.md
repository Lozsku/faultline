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
