# Independent agent rehearsal and handoff feedback

A new agent with an empty conversation was given only the participant files, CLI help and a request for a timed diagnosis. It had no collaborator contact, prior study history or answer key. It ran the published interface from the shared environment. Only the input pair and source are registered in this rehearsal. A fresh CI installation and standalone ZIP exercise were conducted independently of this usability observation.

The [first response](first_response.md) agreed with the pre-written [answer](answer.txt): B overreported receiving-end reactive power on original branch 8 by 6.125 MVAr, and its bus-row reordering was benign. A passed. The participant stopped short of assigning an implementation cause. Elapsed first diagnosis was 16.627 seconds, including 8.407 seconds before launching the diff. Timing is the participant's single self-measurement. There was no human or no-tool comparator.

The participant found it awkward to specify the same source and profile twice. The maintainer added the shared-source command to the shipping release. Replaying the same pair with that interface gave the same inconsistent verdict and witness. This demonstrates the feedback change; the replay gives no separate evidence of faster diagnosis.

```sh
python gridwork-acpf/adapter_review/review.py pair \
  gridwork-acpf/research/lab_program/handoff/participant/source.json \
  gridwork-acpf/research/lab_program/handoff/participant/revision_a.json \
  gridwork-acpf/research/lab_program/handoff/participant/revision_b.json --profile basic
```

Expected CLI exit status is 2 for the intentionally inconsistent B. The assignment and participant input files preceded the response. For a live engineer trial, use fresh hidden files with balanced presentation order. Keep the rubric and key private during that session.
