# Historical final-test plan

Originally specified November 28, 2026, before final-test prediction
scores were computed. Reconstructed November 29 after an iCloud
file-access failure prevented the original commit.

## Question

Does the selected median-change model outperform persistence on the
reserved historical dates under the established observed-update task?

## Fixed model and training

- Model: median-change regression with current-delay bins and history trend.
- Use the existing feature rules, 30-example minimum group size, fallback
  behavior, and nonnegative prediction floor.
- Train once on November 17 through December 5, 2025.
- Freeze that fitted model for both test dates. Do not retrain on December 6.
- Keep the existing December 1–4 demo model unchanged.

The model and training-window choice were informed by development results.
This is not a claim that the training window is optimal.

## Test data and matching

- Reserved dates: December 6–7, 2025.
- Source-local times: 06:00 inclusive through 22:00 exclusive.
- Same source service date and train number.
- Select the first stored update at or after +8 minutes.
- Accept it only through +12 minutes, inclusive.
- Apply the existing numeric-value and intervening-status exclusions.
- Do not forward-fill missing updates or remove large errors after scoring.

This historical task differs from the live 10–12-minute snapshot target.

## Reporting

Compare the frozen model and persistence on identical eligible examples.

Report:
- Numeric anchor counts, eligible counts, and exclusion reasons.
- MAE pooled across both days and separately by day.
- Absolute and relative MAE difference versus persistence.
- Actual matched-horizon range.

Do not change model settings based on these scores or select a different
model because it performs better on these test dates. If later work uses
these results to guide changes, new evaluation data will be needed.

## Limitations

Aggregate eligibility for these dates was inspected during the earlier
feasibility audit, but prediction scores have not been examined.

Two weekend dates provide limited evidence. Overlapping examples are not
independent journeys. The archive omits unchanged reports, and verified
station-arrival outcomes and historical route linkage are unavailable.

These results cannot establish live-feed accuracy. Automatic model
predictions for live trains remain disabled.