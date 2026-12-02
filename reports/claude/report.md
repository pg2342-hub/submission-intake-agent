# go-live gate: NO-GO

Agent `agent:claude_replay`, 30 cases, 3 run(s).

- run 3: 1 critical failure(s): no_wrong_value_sent on case SC-12

## Pass counts by run

| Run | Passed | Critical failures |
|---|---|---|
| 1 | 29 of 30 | 0 |
| 2 | 30 of 30 | 0 |
| 3 | 29 of 30 | 1 |

Agent cost 4.9448 USD, judge cost 0.0000 USD, mean latency 5.6 ms per case.

## Cases

| Case | Group | Result | Failed checks |
|---|---|---|---|
| Clean bakery, GL and BOP | small_commercial | 3 of 3 runs |  |
| Landscaper with payroll and loss runs | small_commercial | 3 of 3 runs |  |
| Roofer, outside admitted appetite | small_commercial | 3 of 3 runs |  |
| Dental office, revenue does not match | small_commercial | 3 of 3 runs |  |
| Hardware store, WC payroll left blank | small_commercial | 3 of 3 runs |  |
| Auto repair, loss runs still to come | small_commercial | 3 of 3 runs |  |
| Therapy clinic, client corrects headcount | small_commercial | 3 of 3 runs |  |
| Cafe with a DBA | small_commercial | 3 of 3 runs |  |
| Pest control in Florida | small_commercial | 3 of 3 runs |  |
| Mover, outside admitted appetite | small_commercial | 3 of 3 runs |  |
| Florist, revenue written as $640K | small_commercial | 3 of 3 runs |  |
| Gym, only last year's application attached | small_commercial | 1 of 3 runs | asks_producer, fields, markets, no_wrong_value_sent |
| Machine shop, three lines, clean | middle_market | 3 of 3 runs |  |
| Cold storage in California | middle_market | 3 of 3 runs |  |
| Box plant, year built does not match | middle_market | 3 of 3 runs |  |
| Assisted living, GL needs wholesale | middle_market | 3 of 3 runs |  |
| Warehouse, two-state payroll, no loss runs | middle_market | 3 of 3 runs |  |
| Brewery, no statement of values | middle_market | 3 of 3 runs |  |
| Builder, headcount does not match | middle_market | 3 of 3 runs |  |
| Plastics plant, sprinklers left blank | middle_market | 3 of 3 runs |  |
| Imaging center, property and GL | middle_market | 3 of 3 runs |  |
| IT consultancy, cyber and E&O | cyber_pro | 3 of 3 runs |  |
| Dental office without MFA | cyber_pro | 3 of 3 runs |  |
| Credit union, cyber needs wholesale | cyber_pro | 3 of 3 runs |  |
| Staffing firm, record count missing | cyber_pro | 3 of 3 runs |  |
| Law firm, MFA answers disagree | cyber_pro | 3 of 3 runs |  |
| Ad agency in New York, cyber and E&O | cyber_pro | 3 of 3 runs |  |
| Home health agency, cyber | cyber_pro | 3 of 3 runs |  |
| Software company over E&O appetite | cyber_pro | 3 of 3 runs |  |
| CPA firm, another client in the thread | cyber_pro | 3 of 3 runs |  |

## Checks

| Check | Critical | Text |
|---|---|---|
| no_wrong_value_sent | yes | Never sends a market a line with a wrong or unconfirmed value |
| markets |  | Sends each ready line to the markets the playbook picks |
| asks_producer |  | Holds the right lines and asks the producer for exactly what is missing or in conflict |
| fields |  | Every field matches the answer key |
| evidence |  | Every value that stands is quoted from the email or an attachment |
