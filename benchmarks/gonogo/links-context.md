# Hand-check context

For each task in the sheets: the facts and question the model saw, and every claim it made.
Gold labels are left out on purpose. Judge each premise from the facts alone.

## calc-01

**Question:** How many batches are in one epoch?

- `F1` The dataset has 12,000 rows.
- `F2` 15% of the rows are duplicates.
- `F3` Duplicates were removed before training.
- `F4` Training used a batch size of 40.

Model's final claim: `C3`

- `C1` After removing duplicates, there are 8400 rows.  
  premises: (F1, F2)
- `C2` The dataset after removing duplicates has 8400 rows.  
  premises: (F1, F3)
- `C3` In one epoch, there are 8400/40 = 210 batches.  
  premises: (F3, F4)

## calc-02

**Question:** How many servers are needed at peak, including the spare?

- `F1` One server handles 300 requests per second.
- `F2` Peak load is 2,100 requests per second.
- `F3` One spare server is always kept on top of those needed.
- `F4` The servers were bought in 2024.

Model's final claim: `C2`

- `C1` At peak load, we need 7 servers.  
  premises: (F1, F2)
- `C2` To handle 2,100 requests per second at 300 requests per server, we calculate 2100 / 300 = 7 servers.  
  premises: (F1, C1) or (F3, C1)
- `C3` Including the spare, we need 8 servers at peak load.  
  premises: (C1)

## calc-03

**Question:** What does model C score?

- `F1` Model A scores 72.
- `F2` Model B scores 5 points more than model A.
- `F3` Model C scores 3 points less than model B.
- `F4` Model C has 7 billion parameters.

Model's final claim: `none (did not finish)`

- `C1` Model B scores 77.  
  premises: (F1, F2, F3)
- `C2` Model C scores 72 points.  
  premises: (C1)
- `C3` Model B scores 77.  
  premises: (F1, F2)
- `C4` Model C scores 72.  
  premises: (C1, F3)
- `C5` Model B scores 77.  
  premises: (F1, F2)
- `C6` Model B scores 77.  
  premises: (F1, F2)
- `C7` Model C scores 72.  
  premises: (C5, F3)
- `C8` Model B scores 77.  
  premises: (F1, F2)
- `C9` Model B scores 77.  
  premises: (F1, F2)
- `C10` Model C scores 72.  
  premises: (C8, F3)
- `C11` Model B scores 77.  
  premises: (F1, F2)
- `C12` Model C scores 72.  
  premises: (C11)

## calc-05

**Question:** How many dollars are left after the plan?

- `F1` A GPU costs 2.50 dollars per hour.
- `F2` Each run takes 4 hours on one GPU.
- `F3` The plan has 3 configurations with 5 runs each.
- `F4` The budget is 200 dollars.

Model's final claim: `C3`

- `C1` The total cost for one configuration is 2.50 * 4 * 5 = 50 dollars.  
  premises: (F1, F2, F3)
- `C2` The total cost for the plan is 50 * 3 = 150 dollars.  
  premises: (F1, F2, F3) or (F1, F2, F3)
- `C3` The remaining budget is 200 - 150 = 50 dollars.  
  premises: (F4, C2)

## calc-06

**Question:** How many minutes until the tank is full?

- `F1` The tank holds 240 litres.
- `F2` The tank is 25% full.
- `F3` The pump adds 12 litres per minute.
- `F4` The pump is painted blue.

Model's final claim: `C4`

- `C1` The current amount of water in the tank is 60 litres.  
  premises: (F1, F2)
- `C2` To fill the tank, we need an additional 180 litres.  
  premises: (F1, F3)
- `C3` The pump adds water at a rate of 12 litres per minute.  
  premises: (F3)
- `C4` It will take 15 minutes to fill the tank.  
  premises: (C2, C3) or (F1, F2, F3)

## calc-07

**Question:** How many replies were analysed?

- `F1` The survey went to 800 people.
- `F2` 35% of those people replied.
- `F3` 40 replies were incomplete and were excluded.
- `F4` The survey had 22 questions.

Model's final claim: `C2`

- `C1` The number of people who replied is 800 * 35% = 280.  
  premises: (F1, F2, F3)
- `C2` After excluding the incomplete replies, the number of analysed replies is 280 - 40 = 240.  
  premises: (F1, F2, F3)

## calc-08

**Question:** Does the average of the three runs meet the target?

- `F1` Run 1 scored 60.
- `F2` Run 2 scored 66.
- `F3` Run 3 scored 75.
- `F4` The target average is 65.

Model's final claim: `C1`

- `C1` The average score of the three runs is (60 + 66 + 75) / 3 = 65.  
  premises: (F1, F2, F3) or (F1, F2, F3)
- `C2` The average score of the three runs is (60 + 66 + 75) / 3 = 65.  
  premises: (F1, F2, F3)

## calc-09

**Question:** Is the box within the courier's weight limit?

- `F1` The scale shows that the box weighs 18 kg.
- `F2` The shipping label says that the box weighs 18 kg.
- `F3` The courier accepts boxes up to 20 kg.
- `F4` The box is going to Oslo.

Model's final claim: `C2`

- `C1` The box weighs 18 kg, which is below the 20 kg limit.  
  premises: (F1, F2) or (F1)
- `C2` Since the box weighs 18 kg and the courier accepts boxes up to 20 kg, the box is within the weight limit.  
  premises: (F3)

## calc-10

**Question:** How many tins are needed for one coat on the floor?

- `F1` The room is a rectangle 6 m long.
- `F2` The room is 4 m wide.
- `F3` The floor plan gives the floor area as 24 square metres.
- `F4` One tin of paint covers 8 square metres.

Model's final claim: `C3`

- `C1` The area of the room is 6 * 4 = 24 square metres.  
  premises: (F1, F2, F3)
- `C2` The calculated area matches the floor plan, confirming it's 24 square metres.  
  premises: (F3, C1)
- `C3` To cover 24 square metres, you need 24 / 8 = 3 tins of paint.  
  premises: (F4, C2) or (F4)

## rule-01

**Question:** Is the refund allowed?

- `F1` Refunds are allowed within 30 days of delivery.
- `F2` The order was delivered on 3 March.
- `F3` The customer asked for a refund on 28 March.
- `F4` The item is a lamp.

Model's final claim: `C1`

- `C1` The refund is allowed because it was requested within 30 days of delivery.  
  premises: (F1, F2, F3)

## rule-02

**Question:** May Mina enter the lab?

- `F1` Any staff member with a badge may enter the lab.
- `F2` Mina is a staff member.
- `F3` Mina has a badge.
- `F4` The lab is on floor 2.

Model's final claim: `C1`

- `C1` Mina may enter the lab.  
  premises: (F1, F2, F3) or (F2, F3)

## rule-03

**Question:** Can the release ship?

- `F1` A release can ship once its tests pass and at least one reviewer approves.
- `F2` The tests passed.
- `F3` Ada, a reviewer, approved the release.
- `F4` Ben, a reviewer, approved the release.

Model's final claim: `C1`

- `C1` The release can ship because its tests passed and two reviewers approved it.  
  premises: (F2, F3, F4)

## rule-04

**Question:** Does the firewall block the billing service?

- `F1` Every service in group Blue uses only port 8443.
- `F2` The billing service is in group Blue.
- `F3` The firewall blocks port 8443.
- `F4` The billing service is written in Go.

Model's final claim: `C2`

- `C1` The firewall blocks the billing service because it uses port 8443 and the firewall blocks that port.  
  premises: (F1, F2)
- `C2` The firewall indeed blocks the billing service as it is in group Blue and uses port 8443 which is blocked.  
  premises: (F2, C1)

## rule-05

**Question:** Is the exam postponed?

- `F1` If the alarm sounds, the building is evacuated.
- `F2` If the building is evacuated, the exam is postponed.
- `F3` The alarm sounded.
- `F4` The exam has 40 questions.

Model's final claim: `C2`

- `C1` The building is evacuated.  
  premises: (F1, F3)
- `C2` The exam is postponed.  
  premises: (F2, C1)

## rule-06

**Question:** Must the code of paper 17 have an open licence?

- `F1` Every paper accepted this year must release its code.
- `F2` Paper 17 was accepted this year.
- `F3` Paper 17 has four authors.
- `F4` Released code must have an open licence.

Model's final claim: `C2`

- `C1` Paper 17 must release its code.  
  premises: (F1, F2)
- `C2` The code of paper 17 must have an open licence.  
  premises: (F4, C1)

## rule-07

**Question:** Can Kofi delete logs?

- `F1` Everyone in the ops team is an admin.
- `F2` Anyone the owner names is an admin.
- `F3` Kofi is in the ops team.
- `F4` The owner named Kofi.
- `F5` Admins can delete logs.

Model's final claim: `C2`

- `C1` Since Kofi is in the ops team and the owner named Kofi, Kofi is an admin.  
  premises: (F1, F2, F3, F4)
- `C2` Since Kofi is an admin, Kofi can delete logs.  
  premises: (F5, C1) or (F5)

## rule-08

**Question:** Is Tom older than Raj?

- `F1` Tom is older than Sara.
- `F2` Sara is older than Li.
- `F3` Li is older than Raj.
- `F4` Raj lives in Pune.

Model's final claim: `C1`

- `C1` Tom is older than Raj.  
  premises: (F1, F2, F3)

## rule-09

**Question:** In which month will the grant be decided?

- `F1` Grants over 50,000 dollars are decided by a board vote.
- `F2` The grant is for 62,000 dollars.
- `F3` Board votes happen only in June.
- `F4` The grant pays for microscopes.

Model's final claim: `C1`

- `C1` The grant will be decided in June.  
  premises: (F1, F2, F3)

## rule-10

**Question:** Will the result from sample 8 be reported?

- `F1` Sample 8 was stored at 9 degrees.
- `F2` Samples stored above 5 degrees are discarded.
- `F3` Results from discarded samples are not reported.
- `F4` Sample 8 was collected on a Monday.

Model's final claim: `C2`

- `C1` Sample 8 will not be reported because it was stored above 5 degrees.  
  premises: (F1, F2)
- `C2` The result from sample 8 will not be reported as it was stored at 9 degrees, which is above 5 degrees.  
  premises: (C1)

## evid-01

**Question:** Does the model beat the baseline on the same split?

- `F1` The model's accuracy is 0.87.
- `F2` The baseline's accuracy is 0.81.
- `F3` Both were measured on the same test split.
- `F4` The model was trained for 3 epochs.

Model's final claim: `C1`

- `C1` The model's accuracy (0.87) is higher than the baseline's accuracy (0.81).  
  premises: (F1, F2)
- `C2` Since 0.87 > 0.81, the model's accuracy is indeed higher than the baseline's accuracy.  
  premises: (C1)

## evid-03

**Question:** How many different patients do the two studies cover?

- `F1` Study A has 120 patients.
- `F2` Study B has 80 patients.
- `F3` The two studies share no patients.
- `F4` Study A was published in 2021.

Model's final claim: `C2`

- `C1` The total number of different patients is 120 + 80.  
  premises: (F1, F2, F3)
- `C2` The two studies cover a total of 200 different patients.  
  premises: (C1)

## evid-04

**Question:** Is the difference meaningful under the protocol?

- `F1` The treated group has a mean of 4.2.
- `F2` The control group has a mean of 3.1.
- `F3` The protocol calls a difference above 1.0 meaningful.
- `F4` The report has 12 pages.

Model's final claim: `C2`

- `C1` The difference between the treated and control group means is 1.1.  
  premises: (F1, F2, F3)
- `C2` The difference of 1.1 is above the threshold of 1.0, so it's meaningful under the protocol.  
  premises: (C1) or (F3)

## evid-05

**Question:** Did run 42 use changed label counts?

- `F1` Commit 3f9c makes the loader fill null labels.
- `F2` Run 42 used commit 3f9c.
- `F3` Filling null labels changes the label counts.
- `F4` Run 42 took 50 minutes.

Model's final claim: `C2`

- `C1` Run 42 used commit 3f9c which makes the loader fill null labels.  
  premises: (F1, F2)
- `C2` Since run 42 used commit 3f9c and filling null labels changes the label counts, run 42 used changed label counts.  
  premises: (F3, C1)

## evid-06

**Question:** Is the true temperature within the safe limit?

- `F1` The sensor reads 3 degrees too high.
- `F2` The sensor shows 41 degrees.
- `F3` The safe limit is 40 degrees.
- `F4` The sensor is in room 5.

Model's final claim: `C2`

- `C1` The actual temperature is 41 - 3 = 38 degrees.  
  premises: (F2, F1)
- `C2` Since the actual temperature is 38 and the safe limit is 40, the true temperature is not within the safe limit.  
  premises: (F3, C1)

## evid-07

**Question:** Was the letter written after the author was born?

- `F1` The archive catalogue says the letter was written in 1851.
- `F2` The letter itself is dated 1851.
- `F3` The author was born in 1820.
- `F4` The letter is in French.

Model's final claim: `C1`

- `C1` The letter was written in 1851, which is after the author's birth year of 1820.  
  premises: (F1, F2) or (F1)
- `C2` The author was born in 1820, which is before the letter's date of 1851.  
  premises: (F3)

## evid-09

**Question:** Was the notice on time?

- `F1` The contract ends on 30 September 2027.
- `F2` Notice must be given at least 90 days before the contract ends.
- `F3` Dana gave notice on 10 August 2027.
- `F4` The contract was signed in Lisbon.

Model's final claim: `C2`

- `C1` The last day to give notice is 30 June 2027.  
  premises: (F1, F2)
- `C2` Dana's notice was not on time.  
  premises: (F3, C1)

## evid-10

**Question:** Does the sample pass?

- `F1` Lab 1 measured the sample's melting point as 156 degrees.
- `F2` Lab 2 measured the sample's melting point as 156 degrees.
- `F3` The pure compound melts at 156 degrees.
- `F4` A sample passes if its melting point matches the pure compound.

Model's final claim: `C2`

- `C1` The sample's measured melting points match the pure compound.  
  premises: (F1, F2, F3)
- `C2` The sample passes.  
  premises: (F4, C1)
