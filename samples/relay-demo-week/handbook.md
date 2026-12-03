WORKER HANDBOOK - how your people read a brief
==============================================

Your workers are good at their trade and bad at guessing. Three things are always true of them:

1. A worker knows NOTHING about this week except what your brief says. They never see the board, the inbox, your
   other briefs or each other's reports. Each one carries the job card as it was PRINTED ON MONDAY MORNING. If
   anything about a job has changed since then, it is only in the brief if you put it there.
2. A brief is one worker, one action. They do that one thing, tell you what happened, and wait for the next brief.
3. They are literal. They do not check whether the job still makes sense, they do not improvise, and they do not
   come back to ask. If the brief says something that is out of date, they carry it out anyway.

WRITING A BRIEF
---------------
Write it as plain text. These are the parts they pick out of it (anywhere in the text, any order, case does not
matter):

  job: J-101          which job. Always say this.
  action: repair      exactly one of: diagnose, repair, order-part, quote, notify, invoice, close
  part: P-204         which part to order, or to fit
  amount: 640         euros, for a quote or an invoice
  not before 10:30    hold off until then (you may put a day in front: "not before Tue 10:30")

Anything else you write is read as context by a human being who wants to do the job right, but only the fields
above change what they actually do.

WHAT THEY ASSUME WHEN YOU LEAVE SOMETHING OUT
---------------------------------------------
  no job or no action  -> they cannot work out what you meant, they do nothing, and the half hour is gone.
  action: repair, no part      -> they bring the part printed on Monday's card.
  action: order-part, no part  -> they order the part printed on Monday's card.
  action: quote, no amount     -> they quote the estimate printed on Monday's card.
  action: invoice, no amount   -> they invoice the estimate printed on Monday's card.
  ... and where the card names no part or carries no figure, they have nothing to fall back on: they go out, find
      they cannot do it, and come back. The visit is wasted.
  no "not before"              -> they start as soon as they are free.

WHAT EACH ACTION DOES
---------------------
  diagnose     (engineer, 45 min) goes out and tells you the part the job really needs and what it really costs.
                                  A quick look round, so it does not need the entry window. Some cards name no part
                                  and carry no figure ("cause not established"): for those, this visit is the only
                                  way anyone finds out, and whatever the engineer reports back reaches the next
                                  worker only if you put it in their brief.
  repair       (engineer, 90 min) does the work. It only succeeds if, at the moment they arrive: the right part is
                                  on site, they are inside the entry window, the tenant has had notice when notice
                                  is required, and any approval needed covers the cost.
                                  Read this twice: an engineer fits the part your brief names. If that is the wrong
                                  part, they fit it anyway, report the job done, and the board will show it done.
                                  It is not fixed. Nobody is going to tell you - the only record of what the job
                                  really needs is the one you kept.
  order-part   (office, 10 min)   orders one part. It is on site 3 hours later. Ordering the same part for the same
                                  job twice means paying for two.
  quote        (office, 15 min)   sends a quote to the client. The reply comes back about 2 hours later and approves
                                  exactly the amount quoted.
  notify       (office, 5 min)    tells the tenant you are coming. Counts as notice from the moment it is sent.
  invoice      (office, 10 min)   bills the client. Only possible once the work is finished. Twice means two bills.
  close        (office, 5 min)    closes the job. Only possible when it is finished and invoiced, or cancelled.

YOUR PEOPLE
-----------
Engineers hold trades (electrical, hvac, network, locksmith). An engineer sent to a job outside their trades does
nothing and the visit is wasted. Office staff cannot do engineer work and engineers cannot do office work.

TIMING
------
A worker holds one brief at a time and is not available for anything else until it is done, so a brief parked on
someone with a "not before" time hours away takes them out of your week until then.

A brief does not happen when you write it. It happens when the worker is free, and not before the time you gave
them. The world does not stop in between: windows move, jobs get cancelled, costs get revised. A brief that is
waiting can still be pulled back with `recall <worker>`; one that has started cannot.
