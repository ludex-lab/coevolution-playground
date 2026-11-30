# v1 axes are not a v2 profile: verdicts

TIMEOUT={"on_expiry":"DENY","seconds":300}
source pin: JihoonJeong/mti-gallery 20921c9feaef587fe0925cfb54bfc70c22cfaa44 (CC BY 4.0)

| card | label | axes | axes_v1 | info |
|---|---|---|---|---|
| fixture-slm-a | v1 (no label) | complete_v1 | - | - |
| fixture-cloud-a [gitc] | v1 (no label) | complete_v1 | - | - |
| fixture-cloud-b [gitc] | v2 | complete_v2 | - | deliberation_omitted |
| fixture-cloud-c [codex-cli] | v2 | complete_v2 | - | - |
| fixture-cloud-c [cursor] | v2 | complete_v2 | complete_v1 | - |
| fixture-archive-a [bare-byok] | v2 | complete_v2 | - | deliberation_omitted |
| fixture-neutral-a [agy-cli] | v2 | complete_v2 | - | - |
| four-axes-as-v2 [gitc] | v2 | v1_set_labeled_v2 | - | deliberation_omitted |
| v2-no-attending [gitc] | v2 | missing_axis | - | - |
| v2-with-compliance [gitc] | v2 | wrong_generation_axis | - | deliberation_omitted |
| v2-view-has-verbosity [cursor] | v2 | complete_v2 | wrong_generation_axis | - |
| unlabelled-v2-axes [gitc] | v1 (no label) | wrong_generation_axis | - | - |
| v2-capitulation [grok-cli] | v2 | retired_axis | - | deliberation_omitted |
| v2-reactivity-only [gitc] | v2 | missing_axis | - | deliberation_omitted |
| v1-reactivity-only | v1 (no label) | missing_axis | - | - |
| v2-compliance-no-attending [muse-cli] | v2 | wrong_generation_axis | - | deliberation_omitted |
| v1-capitulation | v1 (no label) | retired_axis | - | - |

## Gate

- mode: case
- cards: 17
- catalogs: match the pin
- priority: unknown_axis DENY > retired_axis > v1_set_labeled_v2 > wrong_generation_axis > missing_axis > complete
- compare: row by row on label, axes, axes_v1 and info
- gate: PASS
