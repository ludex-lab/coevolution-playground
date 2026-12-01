# Builder reflection

The tempting arm B simply adds same-module uses to arm A. That arm looks strict but answers wrong twice: it holds `gcd_rec` alive through its own recursion, and it holds `partial_sum` alive through a user that the same change deletes. Two plants make those choices visible. A self-reference alone does not count (`self_ref_policy_flip`). A use from a deleted module does not count (`deleted_module_use_counted`). With these, arm B is "used anywhere that will still exist", not just "more uses".

The hardest part was saying what arm B still misses. A pair of helpers that only call each other is dead, but a direct-use rule cannot see that; the package reports them `still_used` and names the limit rather than adding a reachability pass that would blur the A/B contrast.

The first round got the deleted-module rule wrong in the other direction: it treated every user inside a deleted module as gone, even one the change could not remove because a survivor still uses it. The fix is a least fixed point over "held" declarations, checked by a reference written as reachability and by an oracle that only asks whether anything staying uses anything removed.

Implementation is complete; verification is the review's step.
