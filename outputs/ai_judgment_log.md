# AI judgment log (raw notes for M7)

Running notes on where the AI assistant (Claude) helped, how each output was checked, and where it was wrong.

## Where AI helped
- Profiled the raw data and found all planted issues: 13 city spellings, UTC rows from `legacy_pos`, exact and cross-system duplicates, test orders, and refunds as `-R` rows.
- Wrote the DuckDB cleaning SQL, the 12 question queries, the margin build-up, and the experiment statistics (Welch, delta method, CUPED, bootstrap, Holm, novelty trend).

## How it was checked
- **Two independent implementations:** `src/crosscheck.py` (pandas) shares no code with the SQL pipeline. All 12 answers match exactly.
- **Check that the timezone fix works:** before the UTC fix, 3,483 delivered rows (duplicates included) fall at 00-04 before launch, which is impossible. After the fix there are 0.
- **Store-cost check:** the per-order allocation adds up to exactly 896 store-nights x Rs 2,300 = Rs 20,60,800.
- **Duplicate pairs:** after the timestamp and city fixes, 0 duplicate pairs disagree on status, GMV or time.
- **Experiment:** the bootstrap and Mann-Whitney results agree with the Welch/delta-method results for the primary metric.

## Where AI was wrong (caught)
1. **The experiment story was written before the data was checked.** The first draft of `src/experiment.py` had hard-coded verdict text saying the
   lift came "mainly by bringing more people to order at night" and that there was "no novelty fade". When the code ran, the data said the opposite.
   Conversion was not significant (+1.7%, p = 0.38). The lift fell from +37% in week 1 to about 0% in week 8 (trend -4.3 pp/week, p = 0.002).
   Fix: every verdict sentence is now generated from the test results, with conditional wording.
2. **A claim with no check behind it:** the draft said on-time % and delivery minutes "do not differ by group" without computing them.
   Fix: added a real interference check (night on-time 80.36% vs 80.26%, p = 0.82).
3. **Smaller slips:** a profiling query used `partial` and `cost` as column aliases; both are reserved words in DuckDB, so the queries failed. The "All cities" break-even row
   came out empty because NULL-filled placeholder columns were used instead of a real aggregate. Both were found when the code ran.
4. **A plausible but false claim in the redesigned dashboard:** the plain-English Q&A said night deliveries are
   "much faster than day (less traffic at night!)", and the hero said night deliveries "are fast". The data says the opposite.
   Night orders take 12.5 minutes on average vs 9.1 in the day. They are on time more often (80.3% vs 66.6%) only because the night promise is
   15 minutes, not 10. Fixed the wording. Lesson: "on-time %" is relative to the promise, not a measure of speed.
5. **The what-if planner did not reproduce reality at its own baseline.** Its "Real data today" setting rounded the inputs
   (fee Rs 11.58 to Rs 12, volume 32.75 to 32.7) and showed +Rs 9,754 "change vs. real data" when it should show Rs 0.
   Fixed by starting from the exact values. The "Charge Rs 25 to all" scenario now also applies the experiment's
   volume effect (about 7% fewer night orders) instead of assuming demand stays the same.
6. **The first CFO memo left out an option.** It compared the plan with today but not with closing nights in all four cities, which made
   "keep Bengaluru and Mumbai" look like a clear win. A separate Claude reviewer, asked to read it as a sceptical CFO, caught it.
   Re-checked with `sql/04_scenarios.sql`: the plan beats closing everywhere by only Rs 0.66 lakh in 8 weeks, Mumbai is a coin-flip
   (37.2 orders per store-night expected vs 37.1 needed), and if refunds are counted as losses closing everywhere is better. The memo now says so.
