# Virtual flagpole

A demo that its author must be able to explain part by part. Read "How it works" and "Run it" in `README.md` first.

- Simplest thing that works. No fallbacks, production hardening or new abstractions unless asked.
- The server decides, every screen only displays. Rules live in `flagpole/services.py`; views stay thin; the iPhone app has no rules of its own.
- Made-up data only. Keys come from the environment, never from a file in the repo.
- After a change: `uv run python manage.py test flagpole`, and `swift test` in `ios/FlagpoleKit`. Then see it working in the browser or the simulator before calling it done.
- If a file can't be explained in a sentence or two, it is too complicated: say so and simplify.
