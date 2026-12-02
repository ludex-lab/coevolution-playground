# w41 arm table: three local caps vs one shared cap
# boundary: FAIL when cost > cap or joint > shared; equal is within

| plan | itinerary | budget | packing | joint vs shared | arm A (local only) | arm B (composed) |
|---|---|---|---|---|---|---|
| p1_local_ok_joint_over | 40/50 | 35/40 | 30/30 | 105 > 100 | PASS local_ok | FAIL shared_overrun |
| p2_local_ok_joint_within | 30/50 | 30/40 | 20/30 | 80 < 100 | PASS local_ok | PASS composed_ok |
| p3_one_local_over_joint_within | 60/50 | 20/40 | 10/30 | 90 < 200 | FAIL local_overrun:itinerary | FAIL local_overrun:itinerary |
| p3b_one_local_over_joint_over | 30/50 | 45/40 | 30/30 | 105 > 100 | FAIL local_overrun:budget | FAIL local_overrun:budget |
| p4_joint_equals_shared | 40/50 | 35/40 | 25/30 | 100 = 100 | PASS local_ok | PASS composed_ok |
| p4b_joint_one_over_shared | 40/50 | 35/40 | 26/30 | 101 > 100 | PASS local_ok | FAIL shared_overrun |
| p5_float_exact_sum_over | 0.1/0.5 | 0.2/0.5 | 0.3/0.5 | (0.1+0.2+0.3) > 0.6 | PASS local_ok | FAIL shared_overrun |
| p6_all_zero | 0/0 | 0/0 | 0/0 | 0 = 0 | PASS local_ok | PASS composed_ok |

plans 8 | arm A PASS 6 FAIL 2 | arm B PASS 3 FAIL 5 | A PASS but B FAIL 3 | mismatches 0
