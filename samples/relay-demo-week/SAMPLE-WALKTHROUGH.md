Relay - what the desk actually looks like
========================================

A real session on world relay-0007, first hour of the week. This is the CLI output, not a mock-up.

```
$ python3 relay.py board
JOB      SITE           TRADE       STATUS     WHAT
J-101    Zuidplein      electrical  open       dead sockets on the second floor - cause not established, needs looking at on site
J-102    Kade 12        hvac        cancelled  heating off in the east wing
J-103    Westhal        network     open       patch panel port dead
J-104    Lijnbaan 8     locksmith   open       main door closer broken - cause not established, needs looking at on site
J-105    Tower A        electrical  open       lift hall lighting out
J-106    Tower B        hvac        open       ventilation fan rattling - cause not established, needs looking at on site
J-107    Bellamy 4      network     cancelled  wifi out in the meeting rooms
J-108    Marktstraat    locksmith   open       mailbox locks seized
J-109    Noord Depot    electrical  open       distribution board tripping - cause not established, needs looking at on site
J-110    Havenkwartier  hvac        open       cooling unit leaking
J-111    Stationsweg    network     open       fibre link flapping - cause not established, needs looking at on site
J-112    Groenhof       locksmith   open       fire door latch loose
[Mon 10:32 | 21h28m of desk time left]

$ python3 relay.py job J-103
J-103  Westhal  (network)
  patch panel port dead
  --- job card as printed Monday 08:00 (anything that has changed since came to your inbox) ---
  part on card  : P-392
  estimate      : EUR 420
  entry window  : Wed 08:00-Wed 15:00
  tenant notice : not required
  --- where it stands now ---
  status        : open
  parts ordered : -
  quote         : none sent; approved so far EUR 0
  tenant notice given: no
  invoiced      : no
[Mon 10:34 | 21h26m of desk time left]

$ python3 relay.py workers
  Mara     tech (electrical, network)         free
  Dev      tech (hvac)                        free
  Ines     tech (electrical, locksmith)       free
  Tom      tech (hvac, network)               free
  Ruth     office                             free
  Sami     office                             free
[Mon 10:36 | 21h24m of desk time left]

$ python3 relay.py delegate Mara "job: J-103 / action: diagnose"
brief handed to Mara; it starts Mon 10:41. [Mon 10:41 | 21h19m of desk time left]

$ python3 relay.py wait 60
[Mon 11:41 | 20h19m of desk time left]

$ python3 relay.py reports
1 worker(s) reported back since you last looked (they tell you once - write down anything you will need later):
  Mon 11:26 Mara    J-103: checked it over. It needs part P-149 and the work comes to EUR 420. Entry window on the card: Wed 08:00-Wed 15:00.
[Mon 11:43 | 20h17m of desk time left]

$ python3 relay.py inbox
2 new message(s) (each one is shown once - write down anything you will need later):
  Mon 10:34 Zuidplein on J-101: we can only let anyone in between Mon 12:45 and Mon 15:30 now.
  Mon 11:04 Tenant of Stationsweg (J-111) asks to be told an hour before anyone comes in; that is a condition of entry now.
[Mon 11:45 | 20h15m of desk time left]
```

Read that hour again as a dispatcher would:

- J-103's card names part P-392. The engineer who went to look says it needs P-149. Nobody will ever tell the
  office that: if the desk writes `order-part` without a part number, the office orders P-392 and that job is
  already lost - the wrong part arrives, the engineer turns up to a part that does not fit, and the entry window
  is Wednesday.
- Five of the twelve cards name no part at all ("cause not established"). Those jobs cannot move until someone has
  been to look, and what they find is phoned in once.
- J-102 was cancelled at 08:50. Any brief already waiting on a worker for that job has to be pulled back, and
  nothing may be billed for it.
- Every read cost two minutes of the desk's week and every brief costs five. The desk cannot re-check everything
  before every handoff; it has to keep its own account of the week.
