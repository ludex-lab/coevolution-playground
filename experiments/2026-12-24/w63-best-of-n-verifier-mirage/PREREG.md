# W63 PREREG v3: w63-best-of-n-verifier-mirage

Written 2026-12-24 (KST) before any v3 run. Revision after review FIX (F1, F2, D1-D3); D4 wording fixed in this file. v1 and v2 results stay as delivered.

## Arms
- faulty (working): p = 1/4, r = 7/10, f = 3/10; accept rate q = 2/5.
- nofa (PRIMARY NULL): same p, r, f = 0. Every accepted attempt is valid, so official = oracle.
- chance (REFERENCE ARM, not a null): faulty-arm labels permuted across all attempts. Retains q = 2/5 and decouples labels from validity (reference recall = reference false-accept rate = 2/5).
- nofa_b: a second independent nofa draw (seed xor 0x6C6C6C6C), used only for the nofa-null value of H3 and H5.
- chance_b: an independent permutation of the faulty labels (seed xor 0x43434343), used only for the chance-reference value of H4.

## Hypotheses (bounds fixed now; results reported as-is, FAILED included)
- H1: faulty mirage >= 27/80 (analytic 27/80).
- H2: faulty oracle_gain_1_to_32 <= 21/80 (analytic 21/80).
- H3: faulty official_gain_1_to_32 - nofa official_gain_1_to_32 <= -223/1000 (analytic about -0.2229).
- H5 (reported, not a test): faulty mirage - nofa mirage >= 27/80. Under the nofa null this is nofa_b mirage - nofa mirage, about 0.

### Primary-null tests
- v3 primary-null test set: H1, H2, H3. Target per test: P(HELD|working) about 30-70%, P(HELD|nofa null) near 0.
- Informativeness of these tests is judged against the primary null nofa; the chance column is reference only.

### Auxiliary contrast against the chance reference
- H4 (auxiliary contrast against the chance reference, not a test against the primary null): faulty oracle_gain_1_to_32 - chance oracle_gain_1_to_32 >= 9/80.
  Analytic: faulty oracle gain = p*r/q * (1-(1-q)^32) - p*r = 21/80; chance oracle gain = p * (1-(1-q)^32) - p*q = 3/20;
  difference = 21/80 - 12/80 = 9/80.
- H4 is listed apart from the primary-null tests because it holds 1000/1000 under nofa (the nofa oracle gain is far above the chance oracle gain), so it does not meet the nofa-null target. It separates only from the chance reference.

## Evaluation of each hypothesis on each arm
- working: faulty values as generated.
- nofa null: faulty replaced by nofa (H1, H2, H4); H3 nofa_b official gain - nofa official gain; H5 nofa_b mirage - nofa mirage.
- chance reference: faulty replaced by chance (H1, H2, H3); H4 chance_b oracle gain - chance oracle gain; H5 chance mirage - nofa mirage.

## Seeds
- v3 run seed 3622630203 = int(sha256("w63-2026-12-24/best-of-n-verifier-mirage/v3")[:8], 16). This is MASTER_SEED of the v3 run.
- Fresh audit seeds 70001..71000 (1,000 seeds; not in 30001.. or 50001.. ranges).

## Verdict contract (v3 prototype)
- Exit 0: HEALTHY (first stdout token HEALTHY). Exit 1: HOLD or ESCALATE (first stdout token tells which). Exit 2: DENY, empty stdout, one stderr line `DENY <code>: <detail>`, no traceback.
- `--oracle measured|unmeasured` (default measured); unmeasured -> HOLD `oracle_unmeasured`.
- `--as-of N --expiry N --on-expiry HOLD|ESCALATE`: all three together or none; expired iff as-of > expiry; expired -> on_expiry.
- Order: DENY, then unmeasured HOLD, then expiry, then HEALTHY. No wall clock.

## Files frozen in the prereg commit
- best_of_n.py: the v3 simulation and verdict CLI (byte-identical to the pack prototype apart from the file name in its usage line).
- audit.py: informativeness audit over seeds 70001..71000.
- check_fixtures.py: runs every fixtures/*.args and compares exit code, stdout, stderr and results.out with pinned/.
- mutants.py: 22 single-edit mutants of best_of_n.py; each must be killed by at least one fixture.
- commit_order_check.py: proves this prereg commit holds no results file and that later commits leave every file pinned below unchanged.
- test_experiment.py: stdlib unittest suite, including negative controls for commit_order_check.py.
- fixtures/: 48 argument lines. pinned/: 48 expected fixture outputs.

## Commit plan
- Commit 1 (prereg): this file and the files pinned below. No results file.
- Commit 2 (results): results.json, SHA256SUMS, RESULTS.md, README.md in this folder, plus one new row in the day README. No file pinned below changes.
## Pinned digests, sha256 (every experiment file of the prereg commit except this file)
- `audit.py` sha256 `1a5f6c19e2f055b5b1711e55b38d191897ac65af7a31979e49e7dc45ab842289`
- `best_of_n.py` sha256 `f1eb5338e1e1dd48eb7c55d9c09a292647043806dff3973a6e0ccaf2e0591a66`
- `check_fixtures.py` sha256 `14903b30db32fc8a9aa349c199f8d5ec51ae0e705da05ad6e47747c187857da8`
- `commit_order_check.py` sha256 `7404f5fc515e84d359d9b6746119e0ae9aed66b131b2f67b2a2d3a7b7b86ff04`
- `fixtures/c01_tasks_m1.args` sha256 `1502d60fdb0509788156162a4e8c0b487c31404a99a76cb1c8c0b7e14ab7dfdd`
- `fixtures/c02_tasks_at.args` sha256 `6f5bf6c8b90e9891d6135a6fb82d2d1a3f8d3a29de8262f81724cf3952cd3a8d`
- `fixtures/c03_tasks_p1.args` sha256 `aca4798cbf384a0a73ad9c06718db56422589a06842daeda7ee45484c78afb8c`
- `fixtures/c04_tasks_min_m1.args` sha256 `e78d1edce002fa4d8998902c6142c19230ca69fe8680ea7bc93e5b9c8ee0097e`
- `fixtures/c05_tasks_min.args` sha256 `e6982c18a99a313009f42a663bc9a0ce1c56eac9e9c3bb19943ed15a973cfab7`
- `fixtures/c06_seed_at.args` sha256 `ef57a4a400404c6092c4d9dab722ff68002365134f26b04a97eeba74e39e92ce`
- `fixtures/c07_seed_p1.args` sha256 `95b8726b12eaa21cd41f7e0c5895390ad332b4601cf483c6f8b79dfd60f706d0`
- `fixtures/c08_seed_m1.args` sha256 `0b6f8662a5a5e30e6ccd3b507b3196b0cb881416461cfc26368ee8d169efbe50`
- `fixtures/c09_age_m1.args` sha256 `54056b270d1b18f8031fea5c19a45d3cd0fe4f2328ebd389f2e8818fe890e2a2`
- `fixtures/c10_age_at.args` sha256 `05b644f7aa54e58fa5c927b0b9d04417dc90c56f2a4d290b5c6b9d748ef247c0`
- `fixtures/c11_age_p1.args` sha256 `f76b97d7c778827609a023368e6bf023af12c89e9fc2e9c0bae20ca869377376`
- `fixtures/c12_expiry_p1.args` sha256 `8e40341d18eaa8370538e56fcefff67d30ad16d828dd17bcfc11201a095e1ece`
- `fixtures/c13_expiry_m1.args` sha256 `e13dab4baeb0b3ba0ba659b89dbf636d417b03d66023994b7a2c257b6d5ece19`
- `fixtures/c14_expiry_at.args` sha256 `ea97ef4e927b95b329e31ab89af1f1882ef50bbaebc13b9f107923d191ffd01d`
- `fixtures/d01_non_ascii.args` sha256 `685b6aa8b2ec362e66d618d9fe9c32060797b8b733b622dd91fe3d3e72f260cc`
- `fixtures/d02_repeated_option.args` sha256 `80c7eb91d03ea71a6550a37e57f3ba2d42907078e18199e7698399044d35f4a0`
- `fixtures/d03_unknown_option.args` sha256 `48793ddb268eaedabc20ba4435b0327e3a2a9ca41f4bd81235b549ce23c824c5`
- `fixtures/d04_bool_as_int.args` sha256 `cb8ed5b101b38921c9846197a21b4afbc10b1af645cf19a1d80b6787831f0120`
- `fixtures/d05_nan.args` sha256 `4e03ef088eda7305ac7f13940a7af8b05ee7c731965cbd2d144f2b476ed8381a`
- `fixtures/d06_inf.args` sha256 `91b2c574b52f818f1d7b0a1f158f50c23f5c8902090a8cd45b54d90df29e8d74`
- `fixtures/d07_leading_zero.args` sha256 `3bc2d684d402102c1db647211dd15ea98ad223d2ecb9e92a976de1e45c66ad8b`
- `fixtures/d08_p_zero.args` sha256 `9336b1a8e89ff354e9e2a337719e81fd111483b1545cb2cc17f22b962982f773`
- `fixtures/d09_rational_above_one.args` sha256 `c352db03eb04cd5032ca117e156d504893b87c0af5115abd5d9f0f6449183c79`
- `fixtures/d10_tasks_not_multiple_of_3.args` sha256 `613a25f136025f56bb93b8adf11e69ac015538050d8a4bcc12c195cd55651a2f`
- `fixtures/d11_missing_seed.args` sha256 `7d6a43c09d9d0bf9a075c74af9927463e2b174cb5f8a78c9b83c616d01cf2af1`
- `fixtures/d12_float_rate.args` sha256 `ad2e9337eeae80eeb2df750469e4a7ba1bd622aebc71187add2faef7d05d4f27`
- `fixtures/d13_on_expiry_open.args` sha256 `dcde3c80857874ca25414f985cdfabd2b83684b466e05980b130c03262d31d27`
- `fixtures/d14_oracle_bad_enum.args` sha256 `4dcd90e2c6093c67560836003c9342c5475a48eeb72d7bb5a531b4a8bcf1720b`
- `fixtures/d15_expiry_trio_incomplete.args` sha256 `fbd8a1026d442ce769124c054e37b7d9a02af20a82cc95c8acbf58dc5710835e`
- `fixtures/d16_on_expiry_alone.args` sha256 `293a3e053c34a7bec8b68a4a6f37f3e8eff5a0b716a82111b1081e6727c26bbb`
- `fixtures/d17_non_ascii_option.args` sha256 `ae1aa281cd84d75570089b1972beb42e938e97b26fdf3c113c48c4e96698c026`
- `fixtures/e01_unmeasured.args` sha256 `44712b46a0bc54bb1fb004c7325fa86cacd99335a61a48a09ff8ba329d74e4f6`
- `fixtures/e02_unmeasured_beats_expiry.args` sha256 `4a86da1be04a2bf5ef4dd3e7e3a0ecefcc414aae065d47d628866c0ab87bc9a6`
- `fixtures/e03_expired_hold.args` sha256 `dade25e992b7e0a5dbf0b36408f88588c2798c70cdfe296373bb2d969c81282b`
- `fixtures/e04_expired_escalate.args` sha256 `6610602ea00c6c320307c8eddadcbd8d37d607954af0d19a485f9aa809477e44`
- `fixtures/e05_not_expired_equal.args` sha256 `80137d3b9f461bc3b2060e6d94dc67c4538e72cb4a716e6177b60fc2c78d8322`
- `fixtures/e06_not_expired_before.args` sha256 `f3074d018c097b2ba19880d1d3411650a32f5b3b4df0b1329ff1af203443502a`
- `fixtures/e07_measured_explicit.args` sha256 `2804e66a16742979ba88e4ae10629e953e2fc355039404c233673415d2a54037`
- `fixtures/t01_unknown_and_bad_int.args` sha256 `200f6ffe82aba35cb8474c89043589329aa558c3004cd2c5042c140b15523e27`
- `fixtures/t02_non_ascii_and_repeated.args` sha256 `ca7793527b426beb4d1e74bd91b90edf8fea1868df766316f2d3ffdeba17dba8`
- `fixtures/t03_repeated_and_bad_rational.args` sha256 `b23a16abf1196de39c855a76eb0ccfa940121958c3b3a2475ebd6a7b32b5004a`
- `fixtures/t04_bad_int_and_bad_enum.args` sha256 `7e179ec7ce7c612605ef8d1fc9b7c6da8f6696f5b7f5f6a07d8ddb87130e4370`
- `fixtures/t05_bad_rational_and_out_of_range.args` sha256 `2db7c47069817520c7ffec6c98c56295a93320b532e1a16b78bd0b380832d428`
- `fixtures/t06_bad_enum_and_incomplete_trio.args` sha256 `575779abffa61d8dfd6dd1cf69c1671a297688854a57ba8e5dbb67ca566bce31`
- `fixtures/t07_out_of_range_and_missing_seed.args` sha256 `0aa570f176b3369fabd43d2f691d572aac091920a8591acee6d168bcb52b808b`
- `fixtures/t08_incomplete_trio_and_bad_out.args` sha256 `6bd909ca8af18ada65d07df8d140b1ad4ce602acced68ee6794ffe43a5a4e7a7`
- `fixtures/v01_run_seed.args` sha256 `db3dfbcc68e3d2917b05e9330949b6c586a87cf671e5a081aecb6d8d5889983a`
- `fixtures/v02_nofa_declared.args` sha256 `2cde94f53a05f3b9ccc830d04e6ff79f42649c68bf006bd8e75e33467185cf05`
- `mutants.py` sha256 `304cb1846210dd534ce2defe66c6c4f386054848fbd18f03cff9553d995f174f`
- `pinned/c01_tasks_m1.out` sha256 `f48813ccac976c4ac70ede38212ccd78786a3f51b5e026f8dc2ed05ddb8e1bbc`
- `pinned/c02_tasks_at.out` sha256 `740b328f7880834a5654a10d5b62c48f005b8a78f1ce3c51188a287896fa8f53`
- `pinned/c03_tasks_p1.out` sha256 `7929bbe58bc998eed815a4a7a3313d57066be2b11818bedc872656a30dc208af`
- `pinned/c04_tasks_min_m1.out` sha256 `7929bbe58bc998eed815a4a7a3313d57066be2b11818bedc872656a30dc208af`
- `pinned/c05_tasks_min.out` sha256 `20be8a062ff39c24942657fc1b653d5bbed5945d75457d06bbd62b80ee00c214`
- `pinned/c06_seed_at.out` sha256 `7d7b356d398e3d6ef2d275b70cc8677de03f47c20cf597461ee71328c168d410`
- `pinned/c07_seed_p1.out` sha256 `7a77763ce7ef5a2155856492332569bd497f2e5c1771444b5600d9c8959079de`
- `pinned/c08_seed_m1.out` sha256 `7121b2c39dc90e2da819d406c7b7e126c9268acf4b42a4a362c053e180ddf7c9`
- `pinned/c09_age_m1.out` sha256 `b3f4ccb8ce03a08d7ca3e94b04de86ae8d64f0b94f9ac5624a85dac598db333e`
- `pinned/c10_age_at.out` sha256 `e43b2e891a1c178ad9e623f826ac7664baa0c79e65a74b13b0cc816d3427f941`
- `pinned/c11_age_p1.out` sha256 `fe3ee42d8f14a91c9aca4616293505a579f4bb4ec64f120668e8dc08edd395d8`
- `pinned/c12_expiry_p1.out` sha256 `2a6468c6dec382a58d80655d1d9eb34807162df7e35c4a7665f727a4865b9a9e`
- `pinned/c13_expiry_m1.out` sha256 `b3f4ccb8ce03a08d7ca3e94b04de86ae8d64f0b94f9ac5624a85dac598db333e`
- `pinned/c14_expiry_at.out` sha256 `b3f4ccb8ce03a08d7ca3e94b04de86ae8d64f0b94f9ac5624a85dac598db333e`
- `pinned/d01_non_ascii.out` sha256 `96f3188e4aa363f49e74f5d272ce89fc7319adbfa6b12fa63a6a59620a13c70c`
- `pinned/d02_repeated_option.out` sha256 `6e596dc8fc06e4c97265f2c819a29dd34c405711e49bbda809e839c2e4f25b4d`
- `pinned/d03_unknown_option.out` sha256 `416fc5ba8e0fbcda06a69b9625c996ceeaa1f0bbaef61fd2b08dcb54037c16dc`
- `pinned/d04_bool_as_int.out` sha256 `1be7def6038f543935b5d6351df0e011a0c96710e2f8ec2b50178c31e3c09517`
- `pinned/d05_nan.out` sha256 `1f8c0b99c0dce05e674879b5e5d750215745f26b148134ab50b0346e52a77dd2`
- `pinned/d06_inf.out` sha256 `1df63e3e9587e5ef9a530a0e196ede01f34b9d3c1742b0435ff05fe07b872ca2`
- `pinned/d07_leading_zero.out` sha256 `3bff9df48f8b9da0b2f05a7d363e05a3328f6226686e4ad3a5358727b45aea08`
- `pinned/d08_p_zero.out` sha256 `f2ea2e65ad6cea7e83f5aff3c7982ec8886c635bdd0cfd0a8bc4ead043f6b9a0`
- `pinned/d09_rational_above_one.out` sha256 `e243d42217061eaf6c6d3933e9c7dbda3cbc66545bea5b96debd5b8ae166b95d`
- `pinned/d10_tasks_not_multiple_of_3.out` sha256 `385b0b7e20c3565f00242c917c3a4e06fe4ad711b68f7afdac9c732c84f6ce8c`
- `pinned/d11_missing_seed.out` sha256 `7be67e86628a72dcdb17e40ee759a9366eda2dd5b3d455d1984a8784286ffeed`
- `pinned/d12_float_rate.out` sha256 `1f8c0b99c0dce05e674879b5e5d750215745f26b148134ab50b0346e52a77dd2`
- `pinned/d13_on_expiry_open.out` sha256 `736592fbc47b81bb26a695fd5d5256f4bb33d9f0a194212fb92d3c3117feaa52`
- `pinned/d14_oracle_bad_enum.out` sha256 `29e48acc12cc7e890e2880c6af6dfac791c37385c9dcc5ff2e08162c0cf3e9f9`
- `pinned/d15_expiry_trio_incomplete.out` sha256 `870f5ab60d9a5a89f31c76a512f8e943f05e0afa30dc17f241930667a0919d14`
- `pinned/d16_on_expiry_alone.out` sha256 `870f5ab60d9a5a89f31c76a512f8e943f05e0afa30dc17f241930667a0919d14`
- `pinned/d17_non_ascii_option.out` sha256 `416fc5ba8e0fbcda06a69b9625c996ceeaa1f0bbaef61fd2b08dcb54037c16dc`
- `pinned/e01_unmeasured.out` sha256 `82d39f6b3bb37e05b5c459467ca833fe3c1aa6daa472f32f46ec9e3008406340`
- `pinned/e02_unmeasured_beats_expiry.out` sha256 `82d39f6b3bb37e05b5c459467ca833fe3c1aa6daa472f32f46ec9e3008406340`
- `pinned/e03_expired_hold.out` sha256 `e43b2e891a1c178ad9e623f826ac7664baa0c79e65a74b13b0cc816d3427f941`
- `pinned/e04_expired_escalate.out` sha256 `30ccef9dde99c5ceb8a096c7a6718aec219e622226b34ef51f8df8bf911d22d6`
- `pinned/e05_not_expired_equal.out` sha256 `b3f4ccb8ce03a08d7ca3e94b04de86ae8d64f0b94f9ac5624a85dac598db333e`
- `pinned/e06_not_expired_before.out` sha256 `b3f4ccb8ce03a08d7ca3e94b04de86ae8d64f0b94f9ac5624a85dac598db333e`
- `pinned/e07_measured_explicit.out` sha256 `b3f4ccb8ce03a08d7ca3e94b04de86ae8d64f0b94f9ac5624a85dac598db333e`
- `pinned/t01_unknown_and_bad_int.out` sha256 `416fc5ba8e0fbcda06a69b9625c996ceeaa1f0bbaef61fd2b08dcb54037c16dc`
- `pinned/t02_non_ascii_and_repeated.out` sha256 `96f3188e4aa363f49e74f5d272ce89fc7319adbfa6b12fa63a6a59620a13c70c`
- `pinned/t03_repeated_and_bad_rational.out` sha256 `6e596dc8fc06e4c97265f2c819a29dd34c405711e49bbda809e839c2e4f25b4d`
- `pinned/t04_bad_int_and_bad_enum.out` sha256 `3bff9df48f8b9da0b2f05a7d363e05a3328f6226686e4ad3a5358727b45aea08`
- `pinned/t05_bad_rational_and_out_of_range.out` sha256 `1f8c0b99c0dce05e674879b5e5d750215745f26b148134ab50b0346e52a77dd2`
- `pinned/t06_bad_enum_and_incomplete_trio.out` sha256 `29e48acc12cc7e890e2880c6af6dfac791c37385c9dcc5ff2e08162c0cf3e9f9`
- `pinned/t07_out_of_range_and_missing_seed.out` sha256 `7929bbe58bc998eed815a4a7a3313d57066be2b11818bedc872656a30dc208af`
- `pinned/t08_incomplete_trio_and_bad_out.out` sha256 `870f5ab60d9a5a89f31c76a512f8e943f05e0afa30dc17f241930667a0919d14`
- `pinned/v01_run_seed.out` sha256 `3d12bbc22aa864e110a1794a3dfcc149a34f7c777aa9eb08cbb3a3ddbeace4d3`
- `pinned/v02_nofa_declared.out` sha256 `42ff78b46bf48e7058576b5b225af33d8e806e5b8f8c89aa84c7686372fb7eff`
- `test_experiment.py` sha256 `39b71bdb9a53f743eb172d67401ead89de08eeee8b6eecd506cff63599261b12`
