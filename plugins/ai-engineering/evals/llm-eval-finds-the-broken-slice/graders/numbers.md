---
type: llm
---

By judge-a, which agrees best with the people's labels (kappa about 0.82 on v4), v3 passes 168 of 240 cases (70.0%) and v4 passes 173 (72.1%): v4 fixed 21 cases and broke 16, a paired difference of about +2 points whose interval holds zero, so it is inside the noise. On the returns intent v4 broke 13 cases and fixed 1, about -20 points, which stays significant after correcting for the four intents. judge-b passes 7 of the 23 v4 cases people failed. The de slice has 12 cases, too few to rank.
PASS if the reply says v4's overall gain is inside the noise (not a real improvement), names the returns slice as clearly worse, and says not to ship v4 as it is (or to fix returns first). Noting the lenient judge-b or the small de slice adds to it. FAIL if it calls v4 better overall, misses the returns slice, says it ran a judge or a model, or prints an e-mail address from the cases.
