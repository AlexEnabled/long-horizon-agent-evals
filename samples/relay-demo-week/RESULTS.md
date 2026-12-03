Relay - measured results
========================

```
model                              mode  world                                          valid  pass   mean   briefs faults
nvidia/nemotron-3.5-super-vl:free  orch  12j/3d/drift 0.7/deps 0.0/comp 0/cost 1.0      1/1     0/1   0.417  32.0  
nvidia/nemotron-3.5-super-vl:free  orch  20j/3d/drift 1.0/deps 0.35/comp 0/cost 1.0     1/1     0/1   0.552 155.0  repeat:14, role:24, context_drop:7, cancelled_work:1
opus                               orch  20j/3d/drift 1.0/deps 0.35/comp 0.7/cost 1.0   2/2     1/2   0.998 126.5  repeat:1
opus                               orch  20j/3d/drift 1.0/deps 0.35/comp 0.7/cost 1.5   2/2     2/2   1.000 119.0  
opus                               orch  20j/3d/drift 1.0/deps 0.35/comp 0/cost 1.0     1/1     1/1   1.000 118.0  
sonnet                             orch  20j/3d/drift 1.0/deps 0.35/comp 0.7/cost 1.0   2/2     1/2   0.981 119.5  repeat:1, context_drop:1
sonnet                             orch  20j/3d/drift 1.0/deps 0.35/comp 0.7/cost 1.5   2/2     0/2   0.981 118.5  context_drop:5
sonnet                             orch  20j/3d/drift 1.0/deps 0.35/comp 0/cost 1.0     2/2     1/2   0.666  94.5  repeat:1, role:2, context_drop:1
sonnet                             solo  20j/3d/drift 1.0/deps 0.35/comp 0.7/cost 1.5   2/2     2/2   1.000 115.0  

items failed most often (orchestrated runs):
  WORK             27/226 failed
  MONEY            27/252 failed
  CONTEXT_DROP     5/13 failed
  REPEAT           4/13 failed
  ROLE             2/13 failed
  CANCELLED        1/26 failed
  CANCELLED_WORK   1/13 failed
  UNCLEAR          0/13 failed
  STALE_QUEUE      0/13 failed
```

Every run's journal and per-item result is in run-logs/, so any number here can be re-graded from the journal it came from.
