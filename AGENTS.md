# AGENTS.md

The acme-law client intake assistant (Python, pydantic, pyyaml), carried on from course 7,
[icode-course-fde-ship](https://github.com/IcodeNet/icode-course-fde-ship). Read README.md for what it does.

## Commands

```bash
pip install -e ".[dev]"                # install
ruff check .                           # lint
ruff format --check .                  # layout
pytest                                 # offline tests, recorded data only
python -m intake_assistant.<module>    # run one part, e.g. intake_assistant.handover
```

## Rules

- One module per step of the course's Module 7, each standing alone as its step built it. README.md's "Changes since
  the course" lists every way the code differs from the course's solution, each with a test in
  `tests/test_edge_cases.py`. A fix that also applies to the course's solution goes to the course too, so the two
  stay in step.
- A model's reply is data from outside: read it strictly. A name is kept exactly as the client wrote it, a date only
  when the enquiry's own words back it, and the conflict check is listed for a person, never decided.
- Every check answers with a plain list of what is wrong, in a fixed order; an empty list means that part can go
  ahead.
- Invented data only. Acme Law, Midlands IT and every client, enquiry, name, address, key, account and host are
  made up; hosts end in `.example`. No real person's or business's data anywhere.
- Tests and CI run offline on the recorded files in `intake_assistant/data`; never call a model, a cloud or the
  network in a test.
- Pin dependencies to the versions course 7 pins, and add none it does not use.
- Name a limit in README.md's "What it does not cover" rather than adding machinery for it.
- Every change updates the README where it changes what a reader sees.
- British English, present tense, plain words; explain any technical term, id or number.
- Keep it small and readable. Licence: free to use, not to copy or resell (see LICENSE).
