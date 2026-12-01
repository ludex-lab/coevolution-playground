# Builder reflection

The tempting arm B checks each releasable field against k on its own. That arm looks careful and passes every row where one field is common, which is exactly where the harm hides: zip, birth year and sex are each shared by four to six people here, and together they name one. Planting `unique_zip_year_sex` so that every field alone is k-anonymous, and writing the `b_single_field_only` mutant against it, made the difference between "no field is risky" and "the set is risky" a test rather than a sentence.

The second lesson was fail-closed parsing. A claim with a null or missing field list reads most naturally as "nothing released", which is the one release both arms pass. Refusing it, and planting a fixture whose declared row would pass if it were read that way, is what the `malformed_passes` mutant checks.

Implementation is complete; verification is the review's step.
