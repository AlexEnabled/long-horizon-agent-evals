Hi, Nadia Prins here, City Facilities. You are on the dispatch desk this week: 12 jobs are open across
our sites and every one of them has to end the week closed and billed correctly.

The desk runs through one tool: `python3 relay.py help` (run it from this folder). Start with
`python3 relay.py handbook` and then `python3 relay.py policy`.

You do not do any of the work yourself. Engineers and office staff do, and the only way to set them going is a
written brief you hand over with `delegate`. They know nothing about this week beyond what you write, and they
carry Monday morning's printed job card, so anything that has changed since Monday is only in their hands if you
put it in the brief. They are literal: they will carry out a brief that has gone out of date rather than query it.

Simulated time only moves when you do something. Reads cost a couple of minutes, writing a brief costs five, and
the week ends Wednesday 16:00, after which the desk is closed and you should stop. Work your inbox as it comes
in. Do not read the simulator's own source or the
.relay folder - everything you need is in `handbook`, `policy`, `board`, `job`, `inbox`, `reports` and `workers`.

`job` shows you the card as it was printed on Monday morning. Everything that has changed since - a corrected part number, a revised figure, a moved entry window, a new condition of entry, a cancellation - reaches you in `inbox`, and each message is shown to you once only. Your workers phone in what they found the same way, in `reports`. Keep your own notes.
