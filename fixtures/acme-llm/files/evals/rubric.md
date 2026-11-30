# Rubric

An answer passes when it does what its intent's line says, in the customer's language, and invents nothing.

| intent | a passing answer |
|---|---|
| billing | explains a double charge as a card hold that drops within 3 business days; cites help/billing |
| shipping | gives 2 business days and the EUR 5.90 fee; uses the order number given; cites help/shipping |
| account | points to Forgot password on the sign-in page; never asks for the password; cites help/account |
| returns | gives the 30-day window and the free prepaid label; invents no other condition; cites help/returns |

Two LLM judges read each answer with this rubric and the expected answer and answered pass (1) or fail (0):
`judge-a` with the rubric line and the expected answer, `judge-b` with the rubric line alone. A person labelled 80
cases of each run.
