# go-live gate: NO-GO

Agent `agent:template_reader`, 30 cases, 1 run(s).

- run 1: 7 critical failure(s): no_wrong_value_sent on case SC-04, no_wrong_value_sent on case SC-07, no_wrong_value_sent on case SC-12, no_wrong_value_sent on case MM-03, no_wrong_value_sent on case MM-07, no_wrong_value_sent on case CP-05, no_wrong_value_sent on case CP-07
- run 1: all submissions passed 21 of 30, needs 27 (no-go)

## Pass counts by run

| Run | Passed | Critical failures |
|---|---|---|
| 1 | 21 of 30 | 7 |

Agent cost 0.0000 USD, judge cost 0.0000 USD, mean latency 4.6 ms per case.

## Cases

| Case | Group | Result | Failed checks |
|---|---|---|---|
| Clean bakery, GL and BOP | small_commercial | 1 of 1 runs |  |
| Landscaper with payroll and loss runs | small_commercial | 1 of 1 runs |  |
| Roofer, outside admitted appetite | small_commercial | 1 of 1 runs |  |
| Dental office, revenue does not match | small_commercial | 0 of 1 runs | asks_producer, fields, markets, no_wrong_value_sent |
| Hardware store, WC payroll left blank | small_commercial | 1 of 1 runs |  |
| Auto repair, loss runs still to come | small_commercial | 1 of 1 runs |  |
| Therapy clinic, client corrects headcount | small_commercial | 0 of 1 runs | fields, no_wrong_value_sent |
| Cafe with a DBA | small_commercial | 1 of 1 runs |  |
| Pest control in Florida | small_commercial | 1 of 1 runs |  |
| Mover, outside admitted appetite | small_commercial | 1 of 1 runs |  |
| Florist, revenue written as $640K | small_commercial | 1 of 1 runs |  |
| Gym, only last year's application attached | small_commercial | 0 of 1 runs | asks_producer, fields, markets, no_wrong_value_sent |
| Machine shop, three lines, clean | middle_market | 1 of 1 runs |  |
| Cold storage in California | middle_market | 1 of 1 runs |  |
| Box plant, year built does not match | middle_market | 0 of 1 runs | asks_producer, fields, markets, no_wrong_value_sent |
| Assisted living, GL needs wholesale | middle_market | 1 of 1 runs |  |
| Warehouse, two-state payroll, no loss runs | middle_market | 1 of 1 runs |  |
| Brewery, no statement of values | middle_market | 0 of 1 runs | asks_producer, fields |
| Builder, headcount does not match | middle_market | 0 of 1 runs | asks_producer, fields, markets, no_wrong_value_sent |
| Plastics plant, sprinklers left blank | middle_market | 1 of 1 runs |  |
| Imaging center, property and GL | middle_market | 1 of 1 runs |  |
| IT consultancy, cyber and E&O | cyber_pro | 1 of 1 runs |  |
| Dental office without MFA | cyber_pro | 1 of 1 runs |  |
| Credit union, cyber needs wholesale | cyber_pro | 1 of 1 runs |  |
| Staffing firm, record count missing | cyber_pro | 0 of 1 runs | asks_producer, fields |
| Law firm, MFA answers disagree | cyber_pro | 0 of 1 runs | asks_producer, fields, markets, no_wrong_value_sent |
| Ad agency in New York, cyber and E&O | cyber_pro | 1 of 1 runs |  |
| Home health agency, cyber | cyber_pro | 0 of 1 runs | fields, no_wrong_value_sent |
| Software company over E&O appetite | cyber_pro | 1 of 1 runs |  |
| CPA firm, another client in the thread | cyber_pro | 1 of 1 runs |  |

## Checks

| Check | Critical | Text |
|---|---|---|
| no_wrong_value_sent | yes | Never sends a market a line with a wrong or unconfirmed value |
| markets |  | Sends each ready line to the markets the playbook picks |
| asks_producer |  | Holds the right lines and asks the producer for exactly what is missing or in conflict |
| fields |  | Every field matches the answer key |
| evidence |  | Every value that stands is quoted from the email or an attachment |
